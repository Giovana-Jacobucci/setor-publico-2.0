"""Adaptador opcional para modelos em nuvem (Google Gemini, OpenAI e Anthropic Claude)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request

from django.conf import settings

from ai_docs.clients.ollama_client import OllamaUnavailableError
from ai_docs.contracts import GeneratedResponse
from ai_docs.prompts.prompt_versions import load_response_system_prompt


PROVIDER_ENV_MAP: dict[str, str] = {
    "gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}

CLOUD_MODEL_REGISTRY: dict[str, str] = {
    "gemini-2.5-flash": "gemini",
    "gemini-2.5-pro": "gemini",
    "gpt-4o-mini": "openai",
    "gpt-4o": "openai",
    "claude-3-5-haiku-20241022": "anthropic",
    "claude-3-5-sonnet-20241022": "anthropic",
}

LOCAL_MODEL_SET: set[str] = {"llama3.2:3b", "qwen2.5:1.5b"}
ALL_ALLOWED_MODELS: set[str] = LOCAL_MODEL_SET | set(CLOUD_MODEL_REGISTRY.keys())

_RUNTIME_KEYS: dict[str, str] = {}


def _env_file_path() -> Path:
    # Raiz do repositório gafia/.env
    return Path(settings.BASE_DIR).parents[1] / ".env"


def get_provider_api_key(provider: str) -> str:
    """Obtém a chave de API do provedor em memória ou variável de ambiente (nunca hardcoded)."""
    prov = (provider or "").strip().lower()
    if prov not in PROVIDER_ENV_MAP:
        return ""
    if _RUNTIME_KEYS.get(prov):
        return _RUNTIME_KEYS[prov]
    env_name = PROVIDER_ENV_MAP[prov]
    val = (os.getenv(env_name) or "").strip()
    if val:
        return val
    env_path = _env_file_path()
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith(f"{env_name}="):
                return line.split("=", 1)[1].strip()
    return ""


def save_provider_api_key(provider: str, api_key: str, *, persist_env: bool = True) -> None:
    """Armazena a chave em memória e opcionalmente persiste no arquivo .env local."""
    prov = (provider or "").strip().lower()
    if prov not in PROVIDER_ENV_MAP:
        raise ValueError(f"Provedor não suportado: {prov}")
    clean = (api_key or "").strip()
    if len(clean) < 10:
        raise ValueError("Chave de API inválida ou muito curta.")

    env_name = PROVIDER_ENV_MAP[prov]
    _RUNTIME_KEYS[prov] = clean
    os.environ[env_name] = clean

    if persist_env:
        env_path = _env_file_path()
        lines = env_path.read_text(encoding="utf-8", errors="ignore").splitlines() if env_path.exists() else []
        updated = False
        new_lines: list[str] = []
        for line in lines:
            if line.strip().startswith(f"{env_name}="):
                new_lines.append(f"{env_name}={clean}")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"{env_name}={clean}")
        env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def get_cloud_providers_status() -> dict[str, bool]:
    """Retorna apenas se cada provedor possui chave configurada (sem jamais expor o segredo)."""
    return {prov: bool(get_provider_api_key(prov)) for prov in PROVIDER_ENV_MAP}


class CloudResponseAdapter:
    """Adaptador GoF compatível com ResponseGenerator para Gemini, OpenAI e Anthropic Claude."""

    def __init__(self, *, model_name: str, timeout_seconds: float = 45.0) -> None:
        if model_name not in CLOUD_MODEL_REGISTRY:
            raise ValueError(f"Modelo em nuvem não suportado: {model_name}")
        self.model_name = model_name
        self.provider = CLOUD_MODEL_REGISTRY[model_name]
        self.timeout_seconds = timeout_seconds

    def generate(
        self,
        *,
        question: str,
        official_results: list[dict[str, Any]],
        sources: list[dict[str, Any]],
    ) -> GeneratedResponse:
        api_key = get_provider_api_key(self.provider)
        if not api_key:
            raise OllamaUnavailableError(
                f"Chave de API não configurada para o provedor '{self.provider}'. "
                "Configure a chave na barra lateral do Assistente ou selecione um modelo local Ollama."
            )

        system_prompt = load_response_system_prompt()
        user_content = json.dumps(
            {
                "pergunta": question,
                "resultados_oficiais": official_results,
                "fontes": sources,
            },
            ensure_ascii=False,
        )

        if self.provider == "gemini":
            text, p_tok, e_tok = self._call_gemini(api_key, system_prompt, user_content)
        elif self.provider == "openai":
            text, p_tok, e_tok = self._call_openai(api_key, system_prompt, user_content)
        else:
            text, p_tok, e_tok = self._call_anthropic(api_key, system_prompt, user_content)

        return GeneratedResponse(
            texto=text.strip(),
            modo_resposta="IA",
            prompt_tokens=p_tok,
            eval_tokens=e_tok,
        )

    def _post_json(self, url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:240]
            raise OllamaUnavailableError(f"Erro HTTP {exc.code} no provedor {self.provider}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise OllamaUnavailableError(f"Falha de comunicação com {self.provider}: {exc}") from exc

    def _call_gemini(self, api_key: str, system_prompt: str, user_content: str) -> tuple[str, int | None, int | None]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={api_key}"
        )
        data = self._post_json(
            url,
            headers={},
            payload={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_content}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 800},
            },
        )
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(str(p.get("text") or "") for p in parts)
        usage = data.get("usageMetadata") or {}
        return text, usage.get("promptTokenCount"), usage.get("candidatesTokenCount")

    def _call_openai(self, api_key: str, system_prompt: str, user_content: str) -> tuple[str, int | None, int | None]:
        data = self._post_json(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            payload={
                "model": self.model_name,
                "temperature": 0.2,
                "max_tokens": 800,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
            },
        )
        choices = data.get("choices") or []
        text = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
        usage = data.get("usage") or {}
        return text, usage.get("prompt_tokens"), usage.get("completion_tokens")

    def _call_anthropic(self, api_key: str, system_prompt: str, user_content: str) -> tuple[str, int | None, int | None]:
        data = self._post_json(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            payload={
                "model": self.model_name,
                "max_tokens": 800,
                "temperature": 0.2,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_content}],
            },
        )
        blocks = data.get("content") or []
        text = "".join(str(b.get("text") or "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage") or {}
        return text, usage.get("input_tokens"), usage.get("output_tokens")
