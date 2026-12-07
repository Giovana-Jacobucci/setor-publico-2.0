"""Estratégias especializadas de validação e enriquecimento operacional por setor."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from rest_framework.exceptions import ValidationError

from sector.models import Atendimento, CodigoSetor, Empresa, Sector


@dataclass(frozen=True)
class SectorStrategyContext:
    setor: Sector
    empresa: Empresa | None
    data_atendimento: date
    desfecho: str
    values: dict[str, Any]


class SectorValidationStrategy(Protocol):
    """Contrato Strategy (ISP) para comportamento especializado por setor."""

    def validate_and_enrich(self, context: SectorStrategyContext) -> dict[str, Any]:
        ...


class BancoPovoValidationStrategy:
    """Regras especializadas do Banco do Povo além da configuração declarativa."""

    _ALLOWED_STAGES_WITH_APPROVED_VALUE = {"Aprovada", "Liberada"}

    def validate_and_enrich(self, context: SectorStrategyContext) -> dict[str, Any]:
        values = dict(context.values)
        etapa = values.get("BP01")
        if "BP03" in values and etapa not in self._ALLOWED_STAGES_WITH_APPROVED_VALUE:
            raise ValidationError(
                {
                    "campos": {
                        "BP03": [
                            "Valor aprovado só pode ser informado nas etapas 'Aprovada' ou 'Liberada'."
                        ]
                    }
                }
            )
        if "BP08" in values and etapa != "Liberada":
            raise ValidationError(
                {
                    "campos": {
                        "BP08": ["Data da liberação só deve ser informada quando a etapa for 'Liberada'."]
                    }
                }
            )
        return values


class PATValidationStrategy:
    """Regras especializadas do PAT para preservação de vagas, encaminhamentos e orientações."""

    def validate_and_enrich(self, context: SectorStrategyContext) -> dict[str, Any]:
        values = dict(context.values)
        tipo = values.get("PT01")
        if tipo == "Orientação à empresa":
            forbidden = [k for k in ("PT02", "PT07", "PT10", "PT11") if k in values]
            if forbidden:
                raise ValidationError(
                    {
                        "campos": {
                            forbidden[0]: [
                                "Campos de vaga ou encaminhamento não se aplicam a 'Orientação à empresa'."
                            ]
                        }
                    }
                )
        return values


class SebraeValidationStrategy:
    """Regras especializadas do SEBRAE Aqui, incluindo cálculo automático de SB09."""

    def validate_and_enrich(self, context: SectorStrategyContext) -> dict[str, Any]:
        values = dict(context.values)
        # SB09 é calculado exclusivamente no backend dentro da transação (nunca digitado pelo usuário).
        # Conta atendimentos anteriores do mesmo CNPJ em setores de fomento (excluindo PROCON por RN28/RN22).
        if context.empresa is not None:
            previous_count = (
                Atendimento.objects.filter(empresa=context.empresa)
                .exclude(setor__codigo=CodigoSetor.PROCON)
                .count()
            )
        else:
            previous_count = 0
        values["SB09"] = previous_count
        return values


class ProconValidationStrategy:
    """Estratégia estrita do escopo reduzido do PROCON (RF37, RN22, RNF17)."""

    def validate_and_enrich(self, context: SectorStrategyContext) -> dict[str, Any]:
        values = dict(context.values)
        extra = set(values.keys()) - {"PC01"}
        if extra:
            first_key = sorted(extra)[0]
            raise ValidationError(
                {
                    "campos": {
                        first_key: [
                            "O PROCON opera em escopo reduzido e aceita apenas o campo específico PC01."
                        ]
                    }
                }
            )
        return values


_STRATEGIES: dict[str, SectorValidationStrategy] = {
    CodigoSetor.BP: BancoPovoValidationStrategy(),
    CodigoSetor.PAT: PATValidationStrategy(),
    CodigoSetor.SEBRAE: SebraeValidationStrategy(),
    CodigoSetor.PROCON: ProconValidationStrategy(),
}


def get_sector_validation_strategy(setor_codigo: str) -> SectorValidationStrategy:
    strategy = _STRATEGIES.get(setor_codigo)
    if strategy is None:
        raise ValidationError({"setor": f"Setor não suportado para validação: {setor_codigo}."})
    return strategy
