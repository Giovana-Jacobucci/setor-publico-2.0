"""Processador especializado do SEBRAE Aqui (SEBRAE)."""

from __future__ import annotations

from sector.models import CodigoSetor

from .base import BaseAttendanceProcessor


class SebraeAttendanceProcessor(BaseAttendanceProcessor):
    expected_sector_code = CodigoSetor.SEBRAE
