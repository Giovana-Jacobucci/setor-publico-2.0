"""Utilitários de validação temporal e contratos preparatórios preservados para a Parte 7.

Os módulos legados de RAG documental (`rag.py`), indexação (`gafia_docs.py`), projetos
(`insights.py`) e lançamentos manuais (`Atividade`) foram removidos conforme Seção 5.3 e 5.5.
A orquestração oficial com Ollama (`qwen2.5:1.5b` + `llama3.2:3b`), function calling e
Views SQL autorizadas será implementada na Parte 7.
"""

from __future__ import annotations

from datetime import date
from django.conf import settings
from django.utils import timezone


def parse_period(start_text: str | None, end_text: str | None) -> tuple[date, date]:
    """Valida e converte um intervalo ISO AAAA-MM-DD garantindo ordem e ausência de datas futuras (RN09)."""
    try:
        start = date.fromisoformat(str(start_text))
        end = date.fromisoformat(str(end_text))
    except (TypeError, ValueError):
        raise ValueError("Informe datas válidas no formato AAAA-MM-DD.") from None

    if start > end or end > timezone.localdate():
        raise ValueError("O período deve estar em ordem cronológica e não pode terminar no futuro.")
    return start, end


def get_prepared_ollama_metadata() -> dict[str, object]:
    """Retorna os metadados configurados em settings sem realizar chamadas HTTP nesta etapa."""
    cfg = getattr(settings, "OLLAMA_CONFIG", {})
    return {
        "url": cfg.get("URL", "http://127.0.0.1:11434"),
        "router_model": cfg.get("ROUTER_MODEL", "qwen2.5:1.5b"),
        "response_model": cfg.get("RESPONSE_MODEL", "llama3.2:3b"),
        "timeout_seconds": cfg.get("TIMEOUT_SECONDS", 60),
        "max_tool_calls": cfg.get("MAX_TOOL_CALLS", 3),
        "implementado": False,
    }
