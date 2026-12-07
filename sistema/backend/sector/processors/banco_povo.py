"""Processador especializado do setor Banco do Povo (BP)."""

from __future__ import annotations

from sector.models import CodigoSetor

from .base import BaseAttendanceProcessor


class BancoPovoAttendanceProcessor(BaseAttendanceProcessor):
    expected_sector_code = CodigoSetor.BP
