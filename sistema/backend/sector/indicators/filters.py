"""Validação centralizada de filtros temporais (RF21, RN09, RN16)."""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError


def validate_period_filters(
    data_inicio: str | date | None,
    data_fim: str | date | None,
    *,
    default_days: int = 30,
) -> tuple[date, date]:
    """Valida limites inclusivos [data_inicio, data_fim] no fuso America/Sao_Paulo."""
    hoje = timezone.localdate()

    if data_inicio in (None, "") and data_fim in (None, ""):
        return hoje - timedelta(days=default_days), hoje

    if data_inicio in (None, "") or data_fim in (None, ""):
        raise ValidationError({"periodo": "Informe simultaneamente 'data_inicio' e 'data_fim' (AAAA-MM-DD)."})

    try:
        start = data_inicio if isinstance(data_inicio, date) else date.fromisoformat(str(data_inicio).strip())
        end = data_fim if isinstance(data_fim, date) else date.fromisoformat(str(data_fim).strip())
    except ValueError as exc:
        raise ValidationError({"periodo": "Formato de data inválido. Utilize AAAA-MM-DD."}) from exc

    if start > end:
        raise ValidationError({"periodo": "A data inicial não pode ser posterior à data final."})
    if end > hoje:
        raise ValidationError({"periodo": "A data final do filtro não pode estar no futuro (RN09)."})
    return start, end
