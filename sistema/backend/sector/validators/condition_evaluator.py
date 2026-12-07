"""Avaliador declarativo seguro para `condicao_obrigatoria` e `validacao` de CampoSetor."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sector.domain.validation_specs import (
    CompositeConditionSpec,
    CompositeValidationSpec,
    DeclarativeSpecNode,
    LeafConditionSpec,
    LeafValidationSpec,
    parse_condition_spec,
    parse_validation_spec,
)

from .composite import AllOfRule, AnyOfRule
from .contracts import ValidationContext, ValidationRule
from .rules import DateNotInFutureRule, FieldComparisonRule, MaxLengthRule, NumericBoundRule


def evaluate_condition_spec(raw_spec: Any, context: ValidationContext) -> bool:
    """Avalia recursivamente uma especificação `condicao_obrigatoria` já validada."""
    if raw_spec is None:
        return False
    node = parse_condition_spec(raw_spec)
    return _eval_condition_node(node, context)


def _eval_condition_node(node: DeclarativeSpecNode, context: ValidationContext) -> bool:
    if isinstance(node, CompositeConditionSpec):
        if node.combinator == "all":
            return all(_eval_condition_node(child, context) for child in node.children)
        return any(_eval_condition_node(child, context) for child in node.children)

    assert isinstance(node, LeafConditionSpec)
    actual = context.get_value(node.field)
    if node.op == "is_present":
        return context.is_present(actual) is bool(node.value)
    if node.op == "eq":
        return actual == node.value
    if node.op == "neq":
        return actual != node.value
    if node.op == "in":
        return actual in node.value
    if node.op == "not_in":
        return actual not in node.value
    return False  # pragma: no cover


def build_validation_rule_from_spec(
    raw_spec: Any,
    *,
    field_code: str,
    field_name: str,
) -> ValidationRule | None:
    """Converte uma especificação JSON `validacao` em árvore Composite executável."""
    if raw_spec is None:
        return None
    node = parse_validation_spec(raw_spec)
    return _build_validation_node(node, field_code=field_code, field_name=field_name)


def _build_validation_node(
    node: DeclarativeSpecNode,
    *,
    field_code: str,
    field_name: str,
) -> ValidationRule:
    if isinstance(node, CompositeValidationSpec):
        children = [
            _build_validation_node(child, field_code=field_code, field_name=field_name)
            for child in node.children
        ]
        if node.combinator == "all":
            return AllOfRule(children)
        return AnyOfRule(
            children,
            field_code=field_code,
            fallback_message=f"'{field_name}' não atende a nenhuma das condições de validação.",
        )

    assert isinstance(node, LeafValidationSpec)
    if node.op in {"gt", "gte", "lt", "lte"}:
        return NumericBoundRule(field_code, field_name, node.op, Decimal(str(node.value)))
    if node.op == "max_length":
        return MaxLengthRule(field_code, field_name, int(node.value))
    if node.op == "lte_today":
        return DateNotInFutureRule(field_code, field_name)
    if node.op in {"gte_field", "lte_field"}:
        return FieldComparisonRule(
            field_code,
            field_name,
            node.field or "",
            node.op,
            require_target_if_present=True,
        )
    if node.op in {"gte_field_if_present", "lte_field_if_present"}:
        return FieldComparisonRule(
            field_code,
            field_name,
            node.field or "",
            node.op,
            require_target_if_present=False,
        )
    raise ValueError(f"Operador de validação desconhecido: {node.op}")  # pragma: no cover
