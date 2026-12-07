"""Cliente HTTP compartilhado para comunicação local com o Ollama (RNF12, RNF13)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import threading
from typing import Any
import urllib.error
import urllib.request

from django.conf import settings


class OllamaUnavailableError(RuntimeError):
    """Lançada quando o servidor Ollama está inacessível ou excede o timeout."""


_CONCURRENCY_LOCK = threading.BoundedSemaphore(
    max(1, int(os.getenv("OLLAMA_MAX_CONCURRENT_REQUESTS", "1")))
)


@dataclass(frozen=True)
class OllamaChatResult:
    content: str
    model: str
    prompt_eval_count: int | None = None
    eval_count: int | None = None
    total_duration_ms: int | None = None


class OllamaClient:
    """Encapsula chamadas HTTP locais para /api/tags e /api/chat com timeout e controle de concorrência."""

    def __init__(self, *, base_url: str | None = None) -> None:
        cfg = getattr(settings, "OLLAMA_CONFIG", {})
        self.base_url = (base_url or cfg.get("URL") or "http://127.0.0.1:11434").rstrip("/")

    def list_models(self, *, timeout_seconds: float = 3.0) -> list[str]:
        req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise OllamaUnavailableError(f"Ollama indisponível em {self.base_url}: {exc}") from exc

        return [str(m.get("name", "")) for m in (data.get("models") or []) if m.get("name")]

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        timeout_seconds: float = 30.0,
        format_json: bool = False,
        num_predict: int | None = None,
    ) -> OllamaChatResult:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "keep_alive": "15m",
            "options": {
                "temperature": temperature,
            },
        }
        if format_json:
            payload["format"] = "json"
        if num_predict is not None:
            payload["options"]["num_predict"] = int(num_predict)

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        acquired = _CONCURRENCY_LOCK.acquire(timeout=min(timeout_seconds, 10.0))
        if not acquired:
            raise OllamaUnavailableError("Limite de concorrência do Ollama atingido no momento.")
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise OllamaUnavailableError(f"Falha ao consultar modelo {model}: {exc}") from exc
        finally:
            _CONCURRENCY_LOCK.release()

        message = data.get("message") or {}
        content = str(message.get("content") or "").strip()
        total_ns = data.get("total_duration")
        total_ms = int(total_ns / 1_000_000) if isinstance(total_ns, (int, float)) else None
        return OllamaChatResult(
            content=content,
            model=model,
            prompt_eval_count=data.get("prompt_eval_count"),
            eval_count=data.get("eval_count"),
            total_duration_ms=total_ms,
        )
