"""Adaptador do modelo Llama 3.2 3B para geração textual fiel aos dados oficiais (RNF12)."""

from __future__ import annotations

import json
import os
from typing import Any, Protocol

from django.conf import settings

from ai_docs.clients.ollama_client import OllamaClient
from ai_docs.contracts import GeneratedResponse
from ai_docs.prompts.prompt_versions import load_response_system_prompt


class ResponseGenerator(Protocol):
    """Contrato ISP para geração textual contextualizada a partir de resultados já calculados."""

    def generate(
        self,
        *,
        question: str,
        official_results: list[dict[str, Any]],
        sources: list[dict[str, Any]],
    ) -> GeneratedResponse:
        ...


class LlamaAdapter:
    """Adaptador para llama3.2:3b via OllamaClient usando exclusivamente resultados do backend."""

    def __init__(self, *, client: OllamaClient | None = None, model_name: str | None = None) -> None:
        self.client = client or OllamaClient()
        cfg = getattr(settings, "OLLAMA_CONFIG", {})
        self.model_name = model_name or cfg.get("RESPONSE_MODEL") or "llama3.2:3b"
        self.timeout_seconds = float(os.getenv("OLLAMA_RESPONSE_TIMEOUT_SECONDS", "60"))
        self.temperature = float(os.getenv("OLLAMA_RESPONSE_TEMPERATURE", "0.2"))

    def generate(
        self,
        *,
        question: str,
        official_results: list[dict[str, Any]],
        sources: list[dict[str, Any]],
    ) -> GeneratedResponse:
        system_prompt = load_response_system_prompt()
        user_payload = {
            "pergunta": question,
            "resultados_oficiais": official_results,
            "fontes": sources,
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
            format_json=False,
            num_predict=550,
        )
        return GeneratedResponse(
            texto=res.content,
            modo_resposta="IA",
            prompt_tokens=res.prompt_eval_count,
            eval_tokens=res.eval_count,
        )
