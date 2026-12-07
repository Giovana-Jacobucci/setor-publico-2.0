"""Módulo de indicadores setoriais e cruzados do SIGDEI (Parte 5 — Fonte Única de Verdade)."""

from .comparison import IndicatorComparisonService
from .configuration import IndicatorConfigurationService
from .contracts import IndicatorContext, IndicatorQueryPort, IndicatorResult, IndicatorStatus, IndicatorStrategy
from .evolution import IndicatorEvolutionService
from .facade import IndicatorFacade, measure_indicator_query
from .filters import validate_period_filters
from .queries import PostgresIndicatorQueryPort
from .strategies import INDICATOR_STRATEGY_REGISTRY
from .trails import CrossIndicatorTrailService

__all__ = [
    "CrossIndicatorTrailService",
    "INDICATOR_STRATEGY_REGISTRY",
    "IndicatorComparisonService",
    "IndicatorConfigurationService",
    "IndicatorContext",
    "IndicatorEvolutionService",
    "IndicatorFacade",
    "IndicatorQueryPort",
    "IndicatorResult",
    "IndicatorStatus",
    "IndicatorStrategy",
    "PostgresIndicatorQueryPort",
    "measure_indicator_query",
    "validate_period_filters",
]
