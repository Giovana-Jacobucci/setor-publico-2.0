"""Motor de validação configurável e padrão Composite para campos setoriais (RF39)."""

from .composite import AllOfRule, AnyOfRule, ConditionalRule
from .condition_evaluator import build_validation_rule_from_spec, evaluate_condition_spec
from .contracts import ValidationContext, ValidationResult, ValidationRule
from .field_validator import DynamicFieldValidator

__all__ = [
    "AllOfRule",
    "AnyOfRule",
    "ConditionalRule",
    "DynamicFieldValidator",
    "ValidationContext",
    "ValidationResult",
    "ValidationRule",
    "build_validation_rule_from_spec",
    "evaluate_condition_spec",
]
