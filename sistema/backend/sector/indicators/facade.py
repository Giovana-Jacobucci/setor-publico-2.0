"""Façade unificada (GoF Façade) e Decorator de medição do módulo de indicadores (Fonte Única de Verdade)."""

from __future__ import annotations

from functools import wraps
import logging
import time
from typing import Any

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from sector.domain.indicator_contracts import EscopoIndicador
from sector.models import CodigoSetor, ConfiguracaoIndicadorSetor, Indicador, Sector
from users.models import NivelAcesso, Users
from users.policies import can_access_cross_indicators

from .comparison import IndicatorComparisonService
from .configuration import IndicatorConfigurationService
from .contracts import IndicatorContext, IndicatorQueryPort, IndicatorResult, IndicatorStrategy
from .evolution import IndicatorEvolutionService
from .filters import validate_period_filters
from .queries import PostgresIndicatorQueryPort
from .strategies import INDICATOR_STRATEGY_REGISTRY
from .trails import CrossIndicatorTrailService


logger = logging.getLogger("sigdei.indicators")


def measure_indicator_query(operation_name: str):
    """Decorator GoF para telemetria de latência de consulta de indicadores sem dados restritos."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.info("indicator_op=%s elapsed_ms=%s", operation_name, elapsed_ms)

        return wrapper

    return decorator


class IndicatorFacade:
    """Única fonte oficial de cálculo para API, Dashboards, Relatórios PDF e Assistente GAFIA."""

    def __init__(
        self,
        *,
        query_port: IndicatorQueryPort | None = None,
        config_service: IndicatorConfigurationService | None = None,
        trail_service: CrossIndicatorTrailService | None = None,
    ) -> None:
        self.query_port = query_port or PostgresIndicatorQueryPort()
        self.config_service = config_service or IndicatorConfigurationService()
        self.trail_service = trail_service or CrossIndicatorTrailService()
        self.evolution_service = IndicatorEvolutionService(self.query_port)
        self.comparison_service = IndicatorComparisonService(self.query_port)

    def _get_indicator_and_strategy(self, codigo: str) -> tuple[Indicador, IndicatorStrategy]:
        code = str(codigo or "").strip().upper()
        indicador = Indicador.objects.select_related("id_setor").filter(codigo=code, ativo=True).first()
        if indicador is None:
            raise NotFound(f"Indicador '{code}' não encontrado no catálogo oficial.")
        strategy = INDICATOR_STRATEGY_REGISTRY.get(indicador.codigo)
        if strategy is None:
            raise ValidationError({"indicador": f"Estratégia não registrada para '{indicador.codigo}'."})
        return indicador, strategy

    def _authorize_indicator_access(self, *, user: Users, indicador: Indicador) -> None:
        if not user or not getattr(user, "is_authenticated", False) or not user.ativo:
            raise PermissionDenied("Usuário não autenticado ou inativo.")

        if indicador.escopo == EscopoIndicador.CRUZADO:
            if not can_access_cross_indicators(user):
                raise PermissionDenied("Acesso aos indicadores cruzados é restrito a Secretário e Gestores.")
            return

        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            return
        if not user.id_setor_id or indicador.id_setor_id != user.id_setor_id:
            raise PermissionDenied("Não é permitido consultar indicadores detalhados de outro setor.")

    def _resolve_authorized_sector(self, *, user: Users, setor_codigo: str | None) -> Sector:
        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            code = (setor_codigo or "").strip().upper()
            if not code and user.id_setor_id:
                code = user.id_setor.codigo
            if not code:
                sector = Sector.objects.filter(ativo=True, possui_indicadores_proprios=True).order_by("codigo").first()
            else:
                sector = Sector.objects.filter(codigo=code, ativo=True).first()
            if sector is None:
                raise ValidationError({"setor": "Setor inválido ou inativo."})
            if not sector.possui_indicadores_proprios:
                raise ValidationError({"setor": f"O setor {sector.nome} não possui indicadores setoriais próprios."})
            return sector

        if not user.id_setor_id or not user.id_setor.ativo:
            raise PermissionDenied("Seu usuário não possui setor ativo vinculado.")
        if setor_codigo and setor_codigo.strip().upper() != user.id_setor.codigo:
            raise PermissionDenied("Não é permitido consultar indicadores de outro setor.")
        if not user.id_setor.possui_indicadores_proprios:
            raise ValidationError({"setor": f"O setor {user.id_setor.nome} não possui indicadores setoriais próprios."})
        return user.id_setor

    def get_authorized_catalog(self, *, user: Users) -> list[Indicador]:
        qs = Indicador.objects.filter(ativo=True).select_related("id_setor").order_by("codigo")
        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            return list(qs)
        if user.nivel_acesso == NivelAcesso.GESTOR:
            return list(qs.filter(id_setor_id=user.id_setor_id) | qs.filter(escopo=EscopoIndicador.CRUZADO))
        if not user.id_setor_id:
            return []
        return list(qs.filter(id_setor_id=user.id_setor_id))

    @measure_indicator_query("get_indicator")
    def get_indicator(
        self,
        *,
        user: Users,
        codigo: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
    ) -> dict[str, Any]:
        start, end = validate_period_filters(data_inicio, data_fim)
        indicador, strategy = self._get_indicator_and_strategy(codigo)
        self._authorize_indicator_access(user=user, indicador=indicador)
        result: IndicatorResult = strategy.calculate(
            IndicatorContext(indicador=indicador, data_inicio=start, data_fim=end, user=user),
            self.query_port,
        )
        return result.to_dict()

    @measure_indicator_query("get_sector_indicators")
    def get_sector_indicators(
        self,
        *,
        user: Users,
        setor_codigo: str | None = None,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        apenas_configurados: bool = False,
    ) -> dict[str, Any]:
        start, end = validate_period_filters(data_inicio, data_fim)
        sector = self._resolve_authorized_sector(user=user, setor_codigo=setor_codigo)

        if apenas_configurados:
            configured_ids = list(
                ConfiguracaoIndicadorSetor.objects.filter(
                    setor=sector,
                    indicador__id_setor=sector,
                    indicador__ativo=True,
                    exibir=True,
                )
                .order_by("ordem")
                .values_list("indicador_id", flat=True)
            )
            indicadores_map = {
                ind.id_indicador: ind
                for ind in Indicador.objects.filter(
                    id_indicador__in=configured_ids,
                    id_setor=sector,
                    ativo=True,
                ).select_related("id_setor")
            }
            indicadores = [indicadores_map[i] for i in configured_ids if i in indicadores_map]
        else:
            indicadores = list(
                Indicador.objects.filter(id_setor=sector, ativo=True).select_related("id_setor").order_by("codigo")
            )

        resultados = []
        for ind in indicadores:
            strategy = INDICATOR_STRATEGY_REGISTRY.get(ind.codigo)
            if strategy is None:
                continue
            res = strategy.calculate(
                IndicatorContext(indicador=ind, data_inicio=start, data_fim=end, user=user),
                self.query_port,
            )
            resultados.append(res.to_dict())

        return {
            "setor": {"codigo": sector.codigo, "nome": sector.nome},
            "periodo": {"inicio": start.isoformat(), "fim": end.isoformat()},
            "total": len(resultados),
            "indicadores": resultados,
        }

    @measure_indicator_query("get_cross_indicators")
    def get_cross_indicators(
        self,
        *,
        user: Users,
        data_inicio: str | None = None,
        data_fim: str | None = None,
    ) -> dict[str, Any]:
        if not can_access_cross_indicators(user):
            raise PermissionDenied("Acesso aos indicadores cruzados é restrito a Secretário e Gestores.")
        start, end = validate_period_filters(data_inicio, data_fim)
        indicadores = list(
            Indicador.objects.filter(escopo=EscopoIndicador.CRUZADO, ativo=True).order_by("codigo")
        )
        resultados = []
        for ind in indicadores:
            strategy = INDICATOR_STRATEGY_REGISTRY.get(ind.codigo)
            if strategy is None:
                continue
            res = strategy.calculate(
                IndicatorContext(indicador=ind, data_inicio=start, data_fim=end, user=user),
                self.query_port,
            )
            resultados.append(res.to_dict())
        return {
            "escopo": EscopoIndicador.CRUZADO,
            "setores_fomento": [CodigoSetor.SEBRAE, CodigoSetor.BP, CodigoSetor.PAT],
            "periodo": {"inicio": start.isoformat(), "fim": end.isoformat()},
            "total": len(resultados),
            "indicadores": resultados,
        }

    @measure_indicator_query("get_evolution")
    def get_evolution(
        self,
        *,
        user: Users,
        codigo: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        granularidade: str = "mensal",
    ) -> dict[str, Any]:
        start, end = validate_period_filters(data_inicio, data_fim, default_days=180)
        indicador, strategy = self._get_indicator_and_strategy(codigo)
        self._authorize_indicator_access(user=user, indicador=indicador)
        return self.evolution_service.compute_evolution(
            indicador=indicador,
            strategy=strategy,
            user=user,
            data_inicio=start,
            data_fim=end,
            granularidade=granularidade,
        )

    @measure_indicator_query("compare_periods")
    def compare_periods(
        self,
        *,
        user: Users,
        codigo: str,
        inicio_a: str | None,
        fim_a: str | None,
        inicio_b: str | None,
        fim_b: str | None,
    ) -> dict[str, Any]:
        periodo_a = validate_period_filters(inicio_a, fim_a)
        periodo_b = validate_period_filters(inicio_b, fim_b)
        indicador, strategy = self._get_indicator_and_strategy(codigo)
        self._authorize_indicator_access(user=user, indicador=indicador)
        return self.comparison_service.compare(
            indicador=indicador,
            strategy=strategy,
            user=user,
            periodo_a=periodo_a,
            periodo_b=periodo_b,
        )

    @measure_indicator_query("get_cross_trails")
    def get_cross_trails(
        self,
        *,
        user: Users,
        codigo: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
    ) -> dict[str, Any]:
        if not can_access_cross_indicators(user):
            raise PermissionDenied("Detalhamento estratégico de trilhas é restrito a Secretário e Gestores.")
        start, end = validate_period_filters(data_inicio, data_fim)
        indicador, _ = self._get_indicator_and_strategy(codigo)
        if indicador.escopo != EscopoIndicador.CRUZADO:
            raise ValidationError({"indicador": "Detalhamento de trilha aplica-se apenas a indicadores cruzados (IC-01..IC-04)."})
        trails = self.trail_service.get_trails(codigo=indicador.codigo, data_inicio=start, data_fim=end)
        return {
            "codigo": indicador.codigo,
            "nome": indicador.nome,
            "periodo": {"inicio": start.isoformat(), "fim": end.isoformat()},
            "total_empresas": len(trails),
            "trilhas": trails,
        }
