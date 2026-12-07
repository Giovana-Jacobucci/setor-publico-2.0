"""Adaptador do modelo Qwen 2.5 1.5B para classificação de intenção e parâmetros (RNF12)."""

from __future__ import annotations

import json
import os
from typing import Any, Protocol

from django.conf import settings

from ai_docs.clients.ollama_client import OllamaClient
from ai_docs.prompts.prompt_versions import load_router_system_prompt


class IntentClassifier(Protocol):
    """Contrato ISP para classificação de intenção sem execução direta de ferramentas."""

    def classify(
        self,
        *,
        question: str,
        authorized_catalog_summary: list[dict[str, str]],
        authorized_tools: list[str],
        conversation_context: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]:
        ...


class QwenAdapter:
    """Adaptador para qwen2.5:1.5b via OllamaClient com JSON estruturado e temperatura 0."""

    def __init__(self, *, client: OllamaClient | None = None, model_name: str | None = None) -> None:
        self.client = client or OllamaClient()
        cfg = getattr(settings, "OLLAMA_CONFIG", {})
        self.model_name = model_name or cfg.get("ROUTER_MODEL") or "qwen2.5:1.5b"
        self.timeout_seconds = float(os.getenv("OLLAMA_ROUTER_TIMEOUT_SECONDS", "30"))
        self.temperature = float(os.getenv("OLLAMA_ROUTER_TEMPERATURE", "0"))

    def classify(
        self,
        *,
        question: str,
        authorized_catalog_summary: list[dict[str, str]],
        authorized_tools: list[str],
        conversation_context: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]:
        system_prompt = load_router_system_prompt()
        compact_catalog = [
            f"{item['codigo']}: {item['nome']} ({item.get('setor') or 'CRUZADO'})"
            for item in authorized_catalog_summary
        ]
        user_payload = {
            "pergunta_usuario": question,
            "funcoes_autorizadas": authorized_tools,
            "indicadores_autorizados": compact_catalog,
            "contexto_conversa": conversation_context,
        }
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ]
        res = self.client.chat(
            model=self.model_name,
            messages=messages,
            temperature=self.temperature,
            timeout_seconds=self.timeout_seconds,
            format_json=True,
            num_predict=260,
        )
        parsed = json.loads(res.content)
        if not isinstance(parsed, dict):
            raise ValueError("Saída JSON do roteador não é um objeto.")
        return parsed, res.prompt_eval_count, res.eval_count
