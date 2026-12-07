"""Contratos padronizados e abstrações DIP para o módulo de indicadores."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from sector.domain.indicator_contracts import resolve_chart_type
from sector.models import Indicador
from users.models import Users


class IndicatorStatus:
    OK = "OK"
    SEM_DADOS = "SEM_DADOS"
    NAO_CALCULAVEL = "NAO_CALCULAVEL"
    BLOQUEADO = "BLOQUEADO"
    PROVISORIO = "PROVISORIO"


@dataclass(frozen=True)
class IndicatorContext:
    indicador: Indicador
    data_inicio: date
    data_fim: date
    user: Users


@dataclass(frozen=True)
class IndicatorResult:
    codigo: str
    nome: str
    escopo: str
    tipo_dado: str
    unidade: str
    grafico: str
    periodo_inicio: date
    periodo_fim: date
    setores: list[str]
    fonte: str
    data_referencia: str
    status: str
    valor: Decimal | int | None = None
    numerador: Decimal | int | None = None
    denominador: Decimal | int | None = None
    grupos: list[dict[str, Any]] = field(default_factory=list)
    auxiliar: dict[str, Any] = field(default_factory=dict)
    motivo_status: str | None = None
    limitacao: str | None = None

    @staticmethod
    def _serialize_num(val: Decimal | int | None) -> str | int | None:
        if val is None:
            return None
        if isinstance(val, Decimal):
            return f"{val:.2f}"
        return val

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "codigo": self.codigo,
            "nome": self.nome,
            "escopo": self.escopo,
            "tipo": self.tipo_dado.upper(),
            "tipo_dado": self.tipo_dado,
            "unidade": self.unidade,
            "grafico": self.grafico,
            "valor": self._serialize_num(self.valor),
            "numerador": self._serialize_num(self.numerador),
            "denominador": self._serialize_num(self.denominador),
            "periodo": {
                "inicio": self.periodo_inicio.isoformat(),
                "fim": self.periodo_fim.isoformat(),
            },
            "setores": self.setores,
            "fonte": self.fonte,
            "data_referencia": self.data_referencia,
            "status": self.status,
        }
        if self.grupos:
            payload["grupos"] = self.grupos
        if self.auxiliar:
            payload["auxiliar"] = self.auxiliar
        if self.motivo_status:
            payload["motivo_status"] = self.motivo_status
        if self.limitacao:
            payload["limitacao"] = self.limitacao
        return payload


class IndicatorQueryPort(Protocol):
    """Porta de leitura parametrizada sobre Views SQL do PostgreSQL (DIP)."""

    def fetch_scalar_metrics(self, sql: str, params: list[Any]) -> dict[str, Any]:
        ...

    def fetch_grouped_metrics(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        ...


class IndicatorStrategy(Protocol):
    """Contrato Strategy para cálculo determinístico de indicadores."""

    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        ...


def make_result(
    context: IndicatorContext,
    *,
    setores: list[str],
    data_referencia: str,
    status: str,
    valor: Decimal | int | None = None,
    numerador: Decimal | int | None = None,
    denominador: Decimal | int | None = None,
    grupos: list[dict[str, Any]] | None = None,
    auxiliar: dict[str, Any] | None = None,
    motivo_status: str | None = None,
    limitacao: str | None = None,
) -> IndicatorResult:
    ind = context.indicador
    return IndicatorResult(
        codigo=ind.codigo,
        nome=ind.nome,
        escopo=ind.escopo,
        tipo_dado=ind.tipo_dado,
        unidade=ind.unidade,
        grafico=resolve_chart_type(ind.tipo_dado),
        periodo_inicio=context.data_inicio,
        periodo_fim=context.data_fim,
        setores=setores,
        fonte=ind.view_origem,
        data_referencia=data_referencia,
        status=status,
        valor=valor,
        numerador=numerador,
        denominador=denominador,
        grupos=grupos or [],
        auxiliar=auxiliar or {},
        motivo_status=motivo_status,
        limitacao=limitacao,
    )
