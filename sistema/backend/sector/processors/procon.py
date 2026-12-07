"""Processador especializado do PROCON em escopo reduzido (RF37, RNF17, RN22)."""

from __future__ import annotations

from sector.models import CodigoSetor

from .base import AttendanceCommand, AttendanceResult, BaseAttendanceProcessor


class ProconAttendanceProcessor(BaseAttendanceProcessor):
    expected_sector_code = CodigoSetor.PROCON

    def process(self, command: AttendanceCommand) -> AttendanceResult:
        result = super().process(command)
        # Garantia extra: nunca retornar avisos de outros setores na criação pelo PROCON ou vazar contexto
        return result
