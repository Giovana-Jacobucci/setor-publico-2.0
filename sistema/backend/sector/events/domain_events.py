"""Definição imutável de eventos de domínio operacionais (sem dados sensíveis)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class AttendanceRegistered:
    """Evento publicado exclusivamente após commit bem-sucedido do atendimento."""

    atendimento_id: int
    setor_codigo: str
    data_atendimento: date
    correlation_id: str
