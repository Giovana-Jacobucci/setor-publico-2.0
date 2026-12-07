"""Regras individuais (Leaf) do padrão Composite para validação de campos setoriais."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .contracts import ValidationContext, ValidationResult


class RequiredFieldRule:
    """Exige que o campo esteja presente (preservando 0 e False como válidos)."""

    def __init__(self, field_code: str, field_name: str) -> None:
        self.field_code = field_code
        self.field_name = field_name

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.fail(
                self.field_code,
                f"O campo '{self.field_name}' ({self.field_code}) é obrigatório.",
            )
        return ValidationResult.ok()


class AllowedValuesRule:
    """Valida pertencimento a um domínio fechado de valores."""

    def __init__(self, field_code: str, field_name: str, allowed_values: list[str]) -> None:
        self.field_code = field_code
        self.field_name = field_name
        self.allowed_values = tuple(allowed_values)

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.ok()
        if value not in self.allowed_values:
            return ValidationResult.fail(
                self.field_code,
                f"Valor inválido para '{self.field_name}'. Opções permitidas: {', '.join(self.allowed_values)}.",
            )
        return ValidationResult.ok()


class NumericBoundRule:
    """Valida limites numéricos (gt, gte, lt, lte) sem usar float."""

    def __init__(self, field_code: str, field_name: str, op: str, limit: Decimal | int) -> None:
        self.field_code = field_code
        self.field_name = field_name
        self.op = op
        self.limit = Decimal(str(limit))

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.ok()
        numeric = Decimal(str(value))
        checks = {
            "gt": (numeric > self.limit, f"deve ser maior que {self.limit}."),
            "gte": (numeric >= self.limit, f"deve ser maior ou igual a {self.limit}."),
            "lt": (numeric < self.limit, f"deve ser menor que {self.limit}."),
            "lte": (numeric <= self.limit, f"deve ser menor ou igual a {self.limit}."),
        }
        passed, msg = checks[self.op]
        if not passed:
            return ValidationResult.fail(self.field_code, f"'{self.field_name}' {msg}")
        return ValidationResult.ok()


class MaxLengthRule:
    """Valida comprimento máximo de texto."""

    def __init__(self, field_code: str, field_name: str, max_length: int) -> None:
        self.field_code = field_code
        self.field_name = field_name
        self.max_length = int(max_length)

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.ok()
        if len(str(value)) > self.max_length:
            return ValidationResult.fail(
                self.field_code,
                f"'{self.field_name}' deve ter no máximo {self.max_length} caracteres.",
            )
        return ValidationResult.ok()


class DateNotInFutureRule:
    """Garante que uma data não seja posterior à data atual (RN09)."""

    def __init__(self, field_code: str, field_name: str) -> None:
        self.field_code = field_code
        self.field_name = field_name

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.ok()
        if isinstance(value, date) and value > context.today:
            return ValidationResult.fail(
                self.field_code,
                f"'{self.field_name}' não pode estar no futuro.",
            )
        return ValidationResult.ok()


class FieldComparisonRule:
    """Compara valor numérico ou temporal entre dois campos (gte_field, lte_field, *_if_present)."""

    def __init__(
        self,
        field_code: str,
        field_name: str,
        target_field_code: str,
        op: str,
        require_target_if_present: bool = False,
    ) -> None:
        self.field_code = field_code
        self.field_name = field_name
        self.target_field_code = target_field_code
        self.op = op
        self.require_target_if_present = require_target_if_present

    def validate(self, context: ValidationContext) -> ValidationResult:
        value = context.get_value(self.field_code)
        if not context.is_present(value):
            return ValidationResult.ok()

        target_value = context.get_value(self.target_field_code)
        if not context.is_present(target_value):
            if self.require_target_if_present:
                return ValidationResult.fail(
                    self.field_code,
                    f"'{self.field_name}' exige que o campo '{self.target_field_code}' também seja informado.",
                )
            return ValidationResult.ok()

        if isinstance(value, date) and isinstance(target_value, date):
            left, right = value, target_value
        else:
            left, right = Decimal(str(value)), Decimal(str(target_value))

        if self.op in {"gte_field", "gte_field_if_present"} and left < right:
            return ValidationResult.fail(
                self.field_code,
                f"'{self.field_name}' não pode ser menor/anterior a '{self.target_field_code}'.",
            )
        if self.op in {"lte_field", "lte_field_if_present"} and left > right:
            return ValidationResult.fail(
                self.field_code,
                f"'{self.field_name}' não pode ser maior/posterior a '{self.target_field_code}'.",
            )
        return ValidationResult.ok()
