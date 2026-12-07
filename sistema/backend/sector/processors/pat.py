"""Processador especializado do Posto de Atendimento ao Trabalhador (PAT)."""

from __future__ import annotations

from sector.models import CodigoSetor

from .base import BaseAttendanceProcessor


class PATAttendanceProcessor(BaseAttendanceProcessor):
    expected_sector_code = CodigoSetor.PAT
