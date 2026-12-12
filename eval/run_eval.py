"""Evaluation suite comparing keyword vs vector vs hybrid vs hybrid+reranker (PRD Section 15)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.config import load_config
from app.generation.llm_client import LocalLLMClient
from app.generation.prompts import build_qa_messages, extract_citation_indices
from app.generation.verify import verify_answer_claims_lexical
from app.index.store import IndexStore, resolve_index_dir
from app.index.vectors import EmbeddingEngine, VectorIndexCache
from app.retrieval.gate import check_relevance_gate
from app.retrieval.hybrid import RetrievalStrategy, retrieve_candidates
from app.retrieval.rerank import CrossEncoderReranker


def _matches_expected(cand: Any, expected_file: str, expected_page: int) -> bool:
    file_ok = True
    if expected_file:
        exp_lower = expected_file.lower()
        file_ok = (
            exp_lower in cand.path_relatif.lower()
            or Path(cand.path_relatif).name.lower() == Path(expected_file).name.lower()
        )
    page_ok = True if not expected_page else int(cand.page_number) == int(expected_page)
    return file_ok and page_ok


def evaluate_retrieval_strategy(
    store: IndexStore,
    cases: list[dict[str, Any]],
    cfg: dict[str, Any],
    strategy: RetrievalStrategy,
    embedder: EmbeddingEngine | None,
    vector_cache: VectorIndexCache,
    reranker: CrossEncoderReranker | None,
) -> dict[str, Any]:
    in_scope = [c for c in cases if c.get("kategori", "in_scope") != "out_of_scope"]
    out_of_scope = [c for c in cases if c.get("kategori") == "out_of_scope"]

    hits_at_5 = 0
    reciprocal_ranks: list[float] = []
    latencies: list[float] = []
    min_score = float(cfg.get("retrieval", {}).get("min_score", 0.35))

    for case in in_scope:
        res = retrieve_candidates(
            store=store,
            query=case["pertanyaan"],
            config=cfg,
            embedder=embedder,
            vector_cache=vector_cache,
            reranker=reranker,
            strategy=strategy,
            top_k_override=5,
        )
        latencies.append(float(res["latency_ms"]))
        cands = res["candidates"]

        exp_file = str(case.get("file_benar", ""))
        exp_page = int(case.get("halaman_benar", 0) or 0)
        matched_rank = None
        for rank, cand in enumerate(cands[:5], start=1):
            if _matches_expected(cand, exp_file, exp_page):
                matched_rank = rank
                break

        if matched_rank is not None:
            hits_at_5 += 1
            reciprocal_ranks.append(1.0 / matched_rank)
        else:
            reciprocal_ranks.append(0.0)

    rejected_correctly = 0
    for case in out_of_scope:
        res = retrieve_candidates(
            store=store,
            query=case["pertanyaan"],
            config=cfg,
            embedder=embedder,
            vector_cache=vector_cache,
            reranker=reranker,
            strategy=strategy,
            top_k_override=5,
        )
        latencies.append(float(res["latency_ms"]))
        gate = check_relevance_gate(res["candidates"], min_score=min_score)
        if not gate.passed:
            rejected_correctly += 1

    n_in = len(in_scope)
    n_out = len(out_of_scope)
    return {
        "strategy": strategy,
        "in_scope_count": n_in,
        "out_of_scope_count": n_out,
        "hit_at_5": round(hits_at_5 / n_in, 4) if n_in else 0.0,
        "mrr": round(sum(reciprocal_ranks) / n_in, 4) if n_in else 0.0,
        "rejection_accuracy": round(rejected_correctly / n_out, 4) if n_out else 1.0,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
    }


async def evaluate_qa_grounding(
    store: IndexStore,
    cases: list[dict[str, Any]],
    cfg: dict[str, Any],
    embedder: EmbeddingEngine | None,
    vector_cache: VectorIndexCache,
    reranker: CrossEncoderReranker | None,
) -> dict[str, Any]:
    llm_cfg = cfg.get("llm", {})
    client = LocalLLMClient(
        base_url=str(llm_cfg.get("base_url", "http://127.0.0.1:11434/v1")),
        model=str(llm_cfg.get("model", "qwen2.5:3b")),
        api_key=str(llm_cfg.get("api_key", "local-not-needed")),
        timeout_seconds=float(llm_cfg.get("timeout_seconds", 120)),
    )
    status = await client.check_connection()
    if not status["connected"]:
        return {"skipped": True, "reason": status["message"]}

    in_scope = [c for c in cases if c.get("kategori", "in_scope") != "out_of_scope"]
    min_score = float(cfg.get("retrieval", {}).get("min_score", 0.35))
    faithfulness_scores: list[float] = []
    citation_hits = 0

    for case in in_scope:
        res = retrieve_candidates(
            store=store,
            query=case["pertanyaan"],
            config=cfg,
            embedder=embedder,
            vector_cache=vector_cache,
            reranker=reranker,
            strategy="hybrid_rerank" if reranker else "hybrid",
        )
        gate = check_relevance_gate(res["candidates"], min_score=min_score)
        if not gate.passed:
            faithfulness_scores.append(1.0)
            continue

        messages, sources = build_qa_messages(case["pertanyaan"], res["candidates"])
        ans = await client.complete(messages, temperature=0.1, max_tokens=512)
        ver = verify_answer_claims_lexical(ans, sources)
        faithfulness_scores.append(float(ver["faithfulness_score"]))

        cited = extract_citation_indices(ans, max_index=len(sources))
        exp_file = str(case.get("file_benar", "")).lower()
        exp_page = int(case.get("halaman_benar", 0) or 0)
        if any(
            (not exp_file or exp_file in sources[idx - 1]["path_relatif"].lower())
            and (not exp_page or int(sources[idx - 1]["page"]) == exp_page)
            for idx in cited
        ):
            citation_hits += 1

    return {
        "skipped": False,
        "faithfulness_avg": round(sum(faithfulness_scores) / len(faithfulness_scores), 4)
        if faithfulness_scores
        else 0.0,
        "citation_accuracy": round(citation_hits / len(in_scope), 4) if in_scope else 0.0,
    }


def format_markdown_table(rows: list[dict[str, Any]]) -> str:
    header = "| Strategi | Hit@5 | MRR | Akurasi Penolakan | Latensi Rata-rata (ms) |"
    sep = "| --- | ---: | ---: | ---: | ---: |"
    lines = [header, sep]
    for r in rows:
        lines.append(
            f"| `{r['strategy']}` | {r['hit_at_5']*100:.1f}% | {r['mrr']:.3f} | "
            f"{r['rejection_accuracy']*100:.1f}% | {r['avg_latency_ms']:.1f} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluasi retrieval & grounding NoteLens (PRD Bag. 15)")
    parser.add_argument("--cases", default=str(APP_ROOT / "eval" / "sample_eval_cases.json"))
    parser.add_argument("--with-reranker", action="store_true")
    parser.add_argument("--with-llm", action="store_true")
    parser.add_argument("--out", default=str(APP_ROOT / "eval" / "eval_report.json"))
    args = parser.parse_args()

    cfg = load_config()
    store = IndexStore(resolve_index_dir(cfg, APP_ROOT), app_root=APP_ROOT)
    try:
        cases_path = Path(args.cases)
        if cases_path.exists():
            cases = json.loads(cases_path.read_text(encoding="utf-8"))
        else:
            cases = store.list_eval_cases()

        if not cases:
            print("Belum ada kasus uji di eval_cases atau file JSON.")
            return

        emb_cfg = cfg.get("embedding", {})
        embedder = EmbeddingEngine(
            model_id=str(emb_cfg.get("model")),
            cache_dir=str(emb_cfg.get("cache_dir", "models/embeddings")),
            app_root=APP_ROOT,
        )
        vector_cache = VectorIndexCache()
        reranker = None
        strategies: list[RetrievalStrategy] = ["keyword", "vector", "hybrid"]
        if args.with_reranker:
            rr_cfg = cfg.get("reranker", {})
            reranker = CrossEncoderReranker(
                model_id=str(rr_cfg.get("model", "BAAI/bge-reranker-v2-m3-int8")),
                cache_dir=str(rr_cfg.get("cache_dir", "models/reranker")),
                app_root=APP_ROOT,
            )
            strategies.append("hybrid_rerank")

        rows = [
            evaluate_retrieval_strategy(store, cases, cfg, strat, embedder, vector_cache, reranker)
            for strat in strategies
        ]

        qa_summary = None
        if args.with_llm:
            qa_summary = asyncio.run(
                evaluate_qa_grounding(store, cases, cfg, embedder, vector_cache, reranker)
            )

        stats = store.get_index_stats()
        total_docs = stats["total_documents"] or 1
        indexing_success_rate = round(stats["indexed_documents"] / total_docs, 4)

        print(format_markdown_table(rows))
        print(f"\nKeberhasilan indexing: {indexing_success_rate*100:.1f}%")
        if qa_summary:
            print("Evaluasi Q&A LLM:", json.dumps(qa_summary, ensure_ascii=False))

        report = {
            "index_stats": stats,
            "indexing_success_rate": indexing_success_rate,
            "retrieval_comparison": rows,
            "qa_evaluation": qa_summary,
        }
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    finally:
        store.close()


if __name__ == "__main__":
    main()
