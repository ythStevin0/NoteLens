"""Claim verification (FR-26): verify each answer sentence against cited source snippets."""

from __future__ import annotations

import re
from typing import Any

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_CIT_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_WORD_RE = re.compile(r"[\w]{3,}", re.UNICODE)

_STOPWORDS = {
    "yang", "dan", "atau", "dari", "untuk", "pada", "dengan", "adalah", "dalam", "sebagai",
    "oleh", "tersebut", "dapat", "akan", "bisa", "bahwa", "tidak", "juga", "ini", "itu",
    "the", "and", "or", "from", "for", "with", "that", "this", "are", "was", "were", "into",
}

_REFUSAL_MARKERS = (
    "tidak ditemukan di materi",
    "not found in the materials",
    "materi tidak cukup relevan",
)


def _content_tokens(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in _WORD_RE.findall(text)
        if tok.lower() not in _STOPWORDS and not tok.isdigit()
    }


def _parse_citations_in_sentence(sentence: str, max_idx: int) -> list[int]:
    indices: list[int] = []
    for match in _CIT_RE.finditer(sentence):
        for part in match.group(1).split(","):
            try:
                idx = int(part.strip())
                if 1 <= idx <= max_idx and idx not in indices:
                    indices.append(idx)
            except ValueError:
                continue
    return indices


def verify_answer_claims_lexical(
    answer_text: str,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify sentence-level grounding against cited sources deterministically."""
    cleaned = answer_text.strip()
    if not cleaned:
        return {"faithfulness_score": 0.0, "is_refusal": False, "claims": []}

    lower_ans = cleaned.lower()
    if any(marker in lower_ans for marker in _REFUSAL_MARKERS):
        return {
            "faithfulness_score": 1.0,
            "is_refusal": True,
            "claims": [],
        }

    # Split lines first then sentences so bullet lists are evaluated sentence-by-sentence
    sentences: list[str] = []
    for line in cleaned.splitlines():
        line_s = re.sub(r"^[-*\d.)\s]+", "", line).strip()
        if not line_s:
            continue
        for sent in _SENTENCE_SPLIT_RE.split(line_s):
            s = sent.strip()
            if len(s) >= 8:
                sentences.append(s)

    if not sentences:
        sentences = [cleaned]

    source_map = {int(s["index"]): s for s in sources}
    claims: list[dict[str, Any]] = []
    supported_weight = 0.0

    for sent in sentences:
        cited = _parse_citations_in_sentence(sent, max_idx=len(sources))
        sent_without_cits = _CIT_RE.sub("", sent).strip()
        sent_tokens = _content_tokens(sent_without_cits)

        if not cited:
            claims.append(
                {
                    "sentence": sent,
                    "citations": [],
                    "status": "unsupported",
                    "overlap": 0.0,
                    "note": "Kalimat tidak menyertakan sitasi sumber.",
                }
            )
            continue

        cited_text = " ".join(source_map[i]["text"] for i in cited if i in source_map)
        cited_tokens = _content_tokens(cited_text)
        if not sent_tokens:
            overlap = 1.0
        else:
            overlap = len(sent_tokens & cited_tokens) / len(sent_tokens)

        if overlap >= 0.30:
            status = "supported"
            supported_weight += 1.0
            note = "Didukung oleh kutipan sumber."
        elif overlap >= 0.15:
            status = "weak"
            supported_weight += 0.5
            note = "Dukungan kata kunci lemah/parafrase jauh; periksa sumber."
        else:
            status = "unsupported"
            note = "Klaim tidak terverifikasi kuat di potongan kutipan yang dirujuk."

        claims.append(
            {
                "sentence": sent,
                "citations": cited,
                "status": status,
                "overlap": round(overlap, 3),
                "note": note,
            }
        )

    faithfulness = (supported_weight / len(claims)) if claims else 1.0
    return {
        "faithfulness_score": round(faithfulness, 3),
        "is_refusal": False,
        "claims": claims,
    }


async def verify_answer_claims(
    answer_text: str,
    sources: list[dict[str, Any]],
    llm_client: Any | None = None,
    use_llm_judge: bool = False,
) -> dict[str, Any]:
    """Verify answer claims, optionally running an LLM verification pass for weak/paraphrased sentences."""
    result = verify_answer_claims_lexical(answer_text, sources)
    if result["is_refusal"] or not use_llm_judge or llm_client is None or not result["claims"]:
        return result

    needs_judge = [c for c in result["claims"] if c["citations"] and c["status"] != "supported"]
    if not needs_judge:
        return result

    source_map = {int(s["index"]): s for s in sources}
    try:
        updated_weight = 0.0
        for claim in result["claims"]:
            if claim["status"] == "supported":
                updated_weight += 1.0
                continue
            if not claim["citations"]:
                continue
            cited_excerpt = "\n".join(
                f"[{i}] {source_map[i]['text'][:700]}" for i in claim["citations"] if i in source_map
            )
            messages = [
                {
                    "role": "system",
                    "content": "Periksa apakah klaim didukung penuh oleh kutipan. Jawab HANYA dengan satu kata: SUPPORTED atau UNSUPPORTED.",
                },
                {
                    "role": "user",
                    "content": f"KUTIPAN:\n{cited_excerpt}\n\nKLAIM: {claim['sentence']}",
                },
            ]
            verdict = (await llm_client.complete(messages, temperature=0.0, max_tokens=16)).upper()
            if "SUPPORTED" in verdict and "UNSUPPORTED" not in verdict:
                claim["status"] = "supported"
                claim["note"] = "Terverifikasi oleh pengecekan ulang terhadap kutipan."
                updated_weight += 1.0
            elif claim["status"] == "weak":
                updated_weight += 0.5
        result["faithfulness_score"] = round(updated_weight / len(result["claims"]), 3)
    except Exception:
        pass
    return result
