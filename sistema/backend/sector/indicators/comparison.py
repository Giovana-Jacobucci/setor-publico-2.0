"""Serviço reutilizável de comparação determinística entre dois períodos (Seção 27)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sector.domain.indicator_contracts import TipoDadoIndicador
from sector.models import Indicador
from users.models import Users

from .contracts import IndicatorContext, IndicatorQueryPort, IndicatorResult, IndicatorStrategy


_TWO_DECIMALS = Decimal("0.01")
_HUNDRED = Decimal("100")


class IndicatorComparisonService:
    """Calcula diferença absoluta, variação relativa e pontos percentuais entre Período A e Período B."""

    def __init__(self, query_port: IndicatorQueryPort) -> None:
        self.query_port = query_port

    def compare(
        self,
        *,
        indicador: Indicador,
        strategy: IndicatorStrategy,
        user: Users,
        periodo_a: tuple[date, date],
        periodo_b: tuple[date, date],
    ) -> dict[str, Any]:
        res_a: IndicatorResult = strategy.calculate(
            IndicatorContext(indicador=indicador, data_inicio=periodo_a[0], data_fim=periodo_a[1], user=user),
            self.query_port,
        )
        res_b: IndicatorResult = strategy.calculate(
            IndicatorContext(indicador=indicador, data_inicio=periodo_b[0], data_fim=periodo_b[1], user=user),
            self.query_port,
        )

        val_a = Decimal(str(res_a.valor)) if res_a.valor is not None else None
        val_b = Decimal(str(res_b.valor)) if res_b.valor is not None else None

        diff_abs: str | None = None
        variacao_relativa: str | None = None
        variacao_pp: str | None = None
        motivo_variacao: str | None = None

        if val_a is not None and val_b is not None:
            diff = (val_b - val_a).quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
            diff_abs = f"{diff:.2f}"
            if indicador.tipo_dado == TipoDadoIndicador.PORCENTAGEM:
                variacao_pp = f"{diff:.2f}"
            if val_a != 0:
                rel = ((val_b - val_a) / val_a * _HUNDRED).quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
                variacao_relativa = f"{rel:.2f}"
            else:
                motivo_variacao = "Variação relativa não calculável porque o resultado do período A é igual a zero."
        else:
            motivo_variacao = "Comparação numérica indisponível por ausência de valor escalar em um dos períodos."

        return {
            "codigo": indicador.codigo,
            "nome": indicador.nome,
            "unidade": indicador.unidade,
            "tipo_dado": indicador.tipo_dado,
            "fonte": indicador.view_origem,
            "periodo_a": res_a.to_dict(),
            "periodo_b": res_b.to_dict(),
            "diferenca_absoluta": diff_abs,
            "variacao_pontos_percentuais": variacao_pp,
            "variacao_relativa_percentual": variacao_relativa,
            "motivo_variacao": motivo_variacao,
        }
