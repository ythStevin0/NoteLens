"""Local OpenAI-compatible LLM client (Ollama, llama.cpp, llamafile, KoboldCpp, LM Studio)."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator
from urllib.parse import urlparse

import httpx

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def is_local_endpoint(base_url: str) -> bool:
    """Verify endpoint resolves to a loopback host so runtime stays 100% offline."""
    try:
        parsed = urlparse(base_url.strip())
        host = (parsed.hostname or "").lower()
        return host in _LOOPBACK_HOSTS
    except Exception:
        return False


class LocalLLMError(RuntimeError):
    """Raised when local LLM request fails or violates offline loopback policy."""


class LocalLLMClient:
    """Async/Sync client for OpenAI-compatible local LLM servers."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434/v1",
        model: str = "qwen2.5:3b",
        api_key: str = "local-not-needed",
        timeout_seconds: float = 120.0,
        allow_remote: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or "local-not-needed"
        self.timeout_seconds = float(timeout_seconds)
        self.allow_remote = allow_remote

    def _validate_offline_policy(self) -> None:
        if not self.allow_remote and not is_local_endpoint(self.base_url):
            raise LocalLLMError(
                f"Endpoint '{self.base_url}' bukan alamat lokal (127.0.0.1/localhost). "
                "Diblokir demi menjaga mode 100% offline."
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def check_connection(self) -> dict[str, Any]:
        """Check local LLM server reachability and list available models."""
        self._validate_offline_policy()
        url = f"{self.base_url}/models"
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                payload = resp.json()
            models = [m.get("id", "") for m in payload.get("data", []) if isinstance(m, dict) and m.get("id")]
            return {
                "connected": True,
                "base_url": self.base_url,
                "models": models,
                "selected_model_available": (self.model in models) if models else None,
                "message": "Terhubung ke backend LLM lokal.",
            }
        except Exception as exc:
            return {
                "connected": False,
                "base_url": self.base_url,
                "models": [],
                "selected_model_available": False,
                "message": (
                    f"Backend LLM lokal di {self.base_url} tidak merespons ({exc}). "
                    "Pastikan Ollama / llama.cpp / llamafile / LM Studio sedang berjalan."
                ),
            }

    async def complete(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> str:
        """Perform non-streaming chat completion against local OpenAI-compatible API."""
        self._validate_offline_policy()
        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False) as client:
                resp = await client.post(url, headers=self._headers(), json=body)
                resp.raise_for_status()
                data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                return ""
            return str((choices[0].get("message") or {}).get("content") or "").strip()
        except httpx.HTTPError as exc:
            raise LocalLLMError(f"Gagal memanggil LLM lokal ({self.base_url}): {exc}") from exc

    async def stream_complete(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AsyncIterator[str]:
        """Stream delta tokens via OpenAI-compatible SSE chat/completions."""
        self._validate_offline_policy()
        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        try:
            timeout = httpx.Timeout(connect=10.0, read=self.timeout_seconds, write=15.0, pool=10.0)
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
                async with client.stream("POST", url, headers=self._headers(), json=body) as resp:
                    resp.raise_for_status()
                    async for raw_line in resp.aiter_lines():
                        line = raw_line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        payload_str = line[5:].strip()
                        if payload_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload_str)
                        except json.JSONDecodeError:
                            continue
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta") or {}
                        token = delta.get("content")
                        if token:
                            yield str(token)
        except httpx.HTTPError as exc:
            raise LocalLLMError(f"Koneksi streaming LLM lokal terputus ({self.base_url}): {exc}") from exc
