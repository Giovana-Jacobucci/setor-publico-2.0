"""Serviço de verificação de disponibilidade real do Ollama e dos modelos obrigatórios."""

from __future__ import annotations

import os
from typing import Any

from django.conf import settings

from ai_docs.clients.ollama_client import OllamaClient, OllamaUnavailableError


class AssistantHealthService:
    """Verifica status do serviço Ollama e presença de qwen2.5:1.5b e llama3.2:3b."""

    def __init__(self, *, client: OllamaClient | None = None) -> None:
        self.client = client or OllamaClient()

    def check_status(self) -> dict[str, Any]:
        if os.getenv("ASSISTANT_ENABLED", "true").strip().lower() not in {"1", "true", "sim"}:
            return {"status": "DESABILITADO", "modelos_disponiveis": [], "detalhe": "Assistente desabilitado via configuração."}

        cfg = getattr(settings, "OLLAMA_CONFIG", {})
        router_model = cfg.get("ROUTER_MODEL") or "qwen2.5:1.5b"
        response_model = cfg.get("RESPONSE_MODEL") or "llama3.2:3b"

        try:
            models = self.client.list_models(timeout_seconds=3.0)
        except OllamaUnavailableError:
            return {
                "status": "OLLAMA_INDISPONIVEL",
                "modelos_disponiveis": [],
                "router_model": router_model,
                "response_model": response_model,
                "detalhe": "Serviço Ollama indisponível no momento; respostas determinísticas seguem operacionais.",
            }

        has_qwen = any(m == router_model or m.startswith(f"{router_model}:") for m in models)
        has_llama = any(m == response_model or m.startswith(f"{response_model}:") for m in models)

        if not has_qwen and not has_llama:
            st = "DEGRADADO"
        elif not has_qwen:
            st = "MODELO_QWEN_AUSENTE"
        elif not has_llama:
            st = "MODELO_LLAMA_AUSENTE"
        else:
            st = "DISPONIVEL"

        return {
            "status": st,
            "router_model": router_model,
            "response_model": response_model,
            "qwen_pronto": has_qwen,
            "llama_pronto": has_llama,
            "modelos_disponiveis": models,
        }
