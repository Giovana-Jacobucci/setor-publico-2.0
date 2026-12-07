"""Contratos e mapeamentos determinísticos do catálogo de indicadores (RF13, RN10–RN13).

Prepara a aplicação do padrão **Strategy** para visualização e consulta controlada de views,
sem implementar fórmulas ou views simuladas nesta etapa (reservadas para a Parte 5).
"""

from __future__ import annotations

import re
from django.db import models


SAFE_VIEW_IDENTIFIER_RE = re.compile(r"^vw_ind_[a-z0-9_]{3,68}$")


class EscopoIndicador(models.TextChoices):
    SETORIAL = "SETORIAL", "Setorial"
    CRUZADO = "CRUZADO", "Cruzado entre setores"


class TipoDadoIndicador(models.TextChoices):
    NUMERO = "numero", "Número"
    TEMPO_MINUTOS = "tempo_minutos", "Tempo em minutos"
    TEMPO_DIAS = "tempo_dias", "Tempo em dias"
    PORCENTAGEM = "porcentagem", "Porcentagem"


class TipoGraficoIndicador(models.TextChoices):
    BARRAS = "bar", "Gráfico de barras"
    LINHA = "line", "Gráfico de linha"
    DONUT = "doughnut", "Gráfico donut"


CHART_STRATEGY_BY_DATA_TYPE: dict[str, str] = {
    TipoDadoIndicador.NUMERO: TipoGraficoIndicador.BARRAS,
    TipoDadoIndicador.TEMPO_MINUTOS: TipoGraficoIndicador.LINHA,
    TipoDadoIndicador.TEMPO_DIAS: TipoGraficoIndicador.LINHA,
    TipoDadoIndicador.PORCENTAGEM: TipoGraficoIndicador.DONUT,
}


def resolve_chart_type(tipo_dado: str) -> str:
    """Resolve deterministicamente o tipo de gráfico exigido pelas regras RN10 a RN13."""
    try:
        return CHART_STRATEGY_BY_DATA_TYPE[tipo_dado]
    except KeyError as exc:
        raise ValueError(f"Tipo de dado de indicador desconhecido: {tipo_dado!r}") from exc
