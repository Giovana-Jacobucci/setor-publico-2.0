"""Contratos do padrão Composite para validação dinâmica de atendimentos (RF39)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol


@dataclass(frozen=True)
class ValidationResult:
    """Resultado padronizado da execução de uma regra Composite."""

    valid: bool
    errors: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def ok(cls) -> "ValidationResult":
        return cls(valid=True, errors={})

    @classmethod
    def fail(cls, field_code: str, message: str) -> "ValidationResult":
        return cls(valid=False, errors={field_code: [message]})

    def merge(self, other: "ValidationResult") -> "ValidationResult":
        if other.valid:
            return self
        merged: dict[str, list[str]] = {k: list(v) for k, v in self.errors.items()}
        for key, msgs in other.errors.items():
            bucket = merged.setdefault(key, [])
            for msg in msgs:
                if msg not in bucket:
                    bucket.append(msg)
        return ValidationResult(valid=False, errors=merged)


@dataclass(frozen=True)
class ValidationContext:
    """Contexto imutável compartilhado entre regras individuais e compostas."""

    setor_codigo: str
    data_atendimento: date
    desfecho: str
    values: dict[str, Any]
    today: date

    def get_value(self, field_code: str) -> Any:
        if field_code == "desfecho":
            return self.desfecho
        if field_code == "data_atendimento":
            return self.data_atendimento
        return self.values.get(field_code)

    @staticmethod
    def is_present(value: Any) -> bool:
        return value is not None and value != ""


class ValidationRule(Protocol):
    """Contrato único do padrão Composite (Component)."""

    def validate(self, context: ValidationContext) -> ValidationResult:
        ...
