"""Serviço de séries temporais com recomputação determinística por subperíodo (RF27)."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from rest_framework.exceptions import ValidationError

from sector.models import Indicador
from users.models import Users

from .contracts import IndicatorContext, IndicatorQueryPort, IndicatorStrategy


class IndicatorEvolutionService:
    """Gera séries mensais ou anuais recomputando cada janela pela estratégia oficial."""

    def __init__(self, query_port: IndicatorQueryPort) -> None:
        self.query_port = query_port

    def compute_evolution(
        self,
        *,
        indicador: Indicador,
        strategy: IndicatorStrategy,
        user: Users,
        data_inicio: date,
        data_fim: date,
        granularidade: str = "mensal",
    ) -> dict[str, Any]:
        gran = (granularidade or "mensal").strip().lower()
        if gran not in {"mensal", "anual"}:
            raise ValidationError({"granularidade": "Granularidade deve ser 'mensal' ou 'anual'."})

        windows = self._build_windows(data_inicio, data_fim, gran)
        serie: list[dict[str, Any]] = []
        for label, w_start, w_end in windows:
            res = strategy.calculate(
                IndicatorContext(
                    indicador=indicador,
                    data_inicio=w_start,
                    data_fim=w_end,
                    user=user,
                ),
                self.query_port,
            )
            serie.append(
                {
                    "rotulo": label,
                    "inicio": w_start.isoformat(),
                    "fim": w_end.isoformat(),
                    "valor": res._serialize_num(res.valor),
                    "numerador": res._serialize_num(res.numerador),
                    "denominador": res._serialize_num(res.denominador),
                    "status": res.status,
                }
            )

        # Total consolidado do período completo também é recomputado diretamente (nunca soma de médias/percentuais)
        consolidado = strategy.calculate(
            IndicatorContext(
                indicador=indicador,
                data_inicio=data_inicio,
                data_fim=data_fim,
                user=user,
            ),
            self.query_port,
        )

        return {
            "codigo": indicador.codigo,
            "nome": indicador.nome,
            "granularidade": gran,
            "periodo": {"inicio": data_inicio.isoformat(), "fim": data_fim.isoformat()},
            "consolidado": consolidado.to_dict(),
            "serie": serie,
        }

    @staticmethod
    def _build_windows(data_inicio: date, data_fim: date, granularidade: str) -> list[tuple[str, date, date]]:
        windows: list[tuple[str, date, date]] = []
        if granularidade == "anual":
            for year in range(data_inicio.year, data_fim.year + 1):
                w_start = max(data_inicio, date(year, 1, 1))
                w_end = min(data_fim, date(year, 12, 31))
                windows.append((str(year), w_start, w_end))
            return windows

        year, month = data_inicio.year, data_inicio.month
        while (year, month) <= (data_fim.year, data_fim.month):
            last_day = calendar.monthrange(year, month)[1]
            w_start = max(data_inicio, date(year, month, 1))
            w_end = min(data_fim, date(year, month, last_day))
            windows.append((f"{year:04d}-{month:02d}", w_start, w_end))
            if month == 12:
                year += 1
                month = 1
            else:
                month += 1
        return windows
