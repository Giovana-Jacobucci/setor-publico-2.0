"""Fábrica simples parametrizada (Simple Factory) para seleção do processador setorial.

Nota arquitetural (Seção 19): como os 4 processadores compartilham as mesmas dependências
e o Template Method de BaseAttendanceProcessor + SectorValidationStrategy, uma fábrica
parametrizada por código de setor evita hierarquia redundante de criadores vazios.
"""

from __future__ import annotations

from rest_framework.exceptions import ValidationError

from sector.models import CodigoSetor
from sector.processors import (
    BancoPovoAttendanceProcessor,
    BaseAttendanceProcessor,
    PATAttendanceProcessor,
    ProconAttendanceProcessor,
    SebraeAttendanceProcessor,
)


class AttendanceProcessorFactory:
    """Seleciona e instancia o processador setorial pelo código oficial obtido no backend."""

    _PROCESSORS: dict[str, type[BaseAttendanceProcessor]] = {
        CodigoSetor.BP: BancoPovoAttendanceProcessor,
        CodigoSetor.PAT: PATAttendanceProcessor,
        CodigoSetor.SEBRAE: SebraeAttendanceProcessor,
        CodigoSetor.PROCON: ProconAttendanceProcessor,
    }

    @classmethod
    def create_for_sector(cls, sector_code: str, **dependencies) -> BaseAttendanceProcessor:
        processor_cls = cls._PROCESSORS.get(sector_code)
        if processor_cls is None:
            raise ValidationError({"setor": f"Setor inválido ou não suportado: {sector_code}."})
        return processor_cls(**dependencies)
