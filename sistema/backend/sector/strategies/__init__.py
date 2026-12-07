"""Estratégias especializadas por setor (Padrão GoF Strategy)."""

from .sector_validation import (
    BancoPovoValidationStrategy,
    PATValidationStrategy,
    ProconValidationStrategy,
    SebraeValidationStrategy,
    SectorValidationStrategy,
    get_sector_validation_strategy,
)

__all__ = [
    "BancoPovoValidationStrategy",
    "PATValidationStrategy",
    "ProconValidationStrategy",
    "SebraeValidationStrategy",
    "SectorValidationStrategy",
    "get_sector_validation_strategy",
]
