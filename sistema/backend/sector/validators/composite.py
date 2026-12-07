"""Compositores (Composite) de regras individuais e condicionais."""

from __future__ import annotations

from typing import Callable

from .contracts import ValidationContext, ValidationResult, ValidationRule


class AllOfRule:
    """Conjunção lógica (AND): executa todas as sub-regras e agrega todos os erros."""

    def __init__(self, rules: list[ValidationRule] | tuple[ValidationRule, ...]) -> None:
        self.rules = tuple(rules)

    def validate(self, context: ValidationContext) -> ValidationResult:
        result = ValidationResult.ok()
        for rule in self.rules:
            result = result.merge(rule.validate(context))
        return result


class AnyOfRule:
    """Disjunção lógica (OR): aprova se ao menos uma sub-regra for válida."""

    def __init__(
        self,
        rules: list[ValidationRule] | tuple[ValidationRule, ...],
        field_code: str,
        fallback_message: str,
    ) -> None:
        self.rules = tuple(rules)
        self.field_code = field_code
        self.fallback_message = fallback_message

    def validate(self, context: ValidationContext) -> ValidationResult:
        if not self.rules:
            return ValidationResult.ok()
        for rule in self.rules:
            res = rule.validate(context)
            if res.valid:
                return ValidationResult.ok()
        return ValidationResult.fail(self.field_code, self.fallback_message)


class ConditionalRule:
    """Executa a regra interna somente quando o predicado de contexto for verdadeiro."""

    def __init__(
        self,
        predicate: Callable[[ValidationContext], bool],
        inner_rule: ValidationRule,
    ) -> None:
        self.predicate = predicate
        self.inner_rule = inner_rule

    def validate(self, context: ValidationContext) -> ValidationResult:
        if not self.predicate(context):
            return ValidationResult.ok()
        return self.inner_rule.validate(context)
