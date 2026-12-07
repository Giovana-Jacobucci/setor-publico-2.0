"""Representação declarativa e validação estrutural das regras de campos dinâmicos (RF39).

Aplica o padrão GoF **Composite** na fundação:
- Permite representar tanto regras/condições atômicas (folhas) quanto grupos lógicos
  compostos (`all` / `any`) de forma recursiva, previsível e segura;
- Proíbe terminantemente código Python executável, expressões `eval` ou SQL arbitrário.
- A avaliação em tempo de execução dos atendimentos será conectada na Parte 4.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

from django.core.exceptions import ValidationError


FIELD_REF_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,39}$")

ALLOWED_CONDITION_OPS = frozenset(
    {
        "eq",
        "neq",
        "in",
        "not_in",
        "is_present",
    }
)

ALLOWED_VALIDATION_OPS = frozenset(
    {
        "gt",
        "gte",
        "lt",
        "lte",
        "gte_field",
        "lte_field",
        "gte_field_if_present",
        "lte_field_if_present",
        "lte_today",
        "max_length",
    }
)

FORBIDDEN_KEYS = frozenset({"eval", "exec", "sql", "query", "lambda", "python", "__class__"})


class DeclarativeSpecNode(Protocol):
    """Contrato estrutural do padrão Composite para especificações declarativas."""

    def to_dict(self) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class LeafConditionSpec:
    """Nó folha de condição de obrigatoriedade (ex.: BP01 in ['Aprovada', 'Liberada'])."""

    field: str
    op: str
    value: Any

    def to_dict(self) -> dict[str, Any]:
        return {"field": self.field, "op": self.op, "value": self.value}


@dataclass(frozen=True)
class CompositeConditionSpec:
    """Nó composto (`all` = conjunção AND; `any` = disjunção OR) contendo folhas ou subgrupos."""

    combinator: str
    children: tuple[DeclarativeSpecNode, ...]

    def to_dict(self) -> dict[str, Any]:
        return {self.combinator: [child.to_dict() for child in self.children]}


@dataclass(frozen=True)
class LeafValidationSpec:
    """Nó folha de validação de valor/comparação entre campos."""

    op: str
    value: Any = None
    field: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"op": self.op}
        if self.field is not None:
            payload["field"] = self.field
        if self.value is not None:
            payload["value"] = self.value
        return payload


@dataclass(frozen=True)
class CompositeValidationSpec:
    """Nó composto (`all` / `any`) para múltiplas regras de validação em um mesmo campo."""

    combinator: str
    children: tuple[DeclarativeSpecNode, ...]

    def to_dict(self) -> dict[str, Any]:
        return {self.combinator: [child.to_dict() for child in self.children]}


def _reject_forbidden_keys(mapping: dict[str, Any], context_label: str) -> None:
    lowered = {str(k).lower() for k in mapping.keys()}
    overlap = lowered & FORBIDDEN_KEYS
    if overlap:
        raise ValidationError(
            f"{context_label}: chaves executáveis ou inseguras não são permitidas ({sorted(overlap)})."
        )


def parse_condition_spec(raw: Any, *, depth: int = 0) -> DeclarativeSpecNode:
    """Valida e converte um JSON de `condicao_obrigatoria` em árvore Composite segura."""
    if depth > 5:
        raise ValidationError("condicao_obrigatoria excede a profundidade máxima de composição (5).")
    if not isinstance(raw, dict) or not raw:
        raise ValidationError("condicao_obrigatoria deve ser um objeto JSON não vazio.")

    _reject_forbidden_keys(raw, "condicao_obrigatoria")

    if "all" in raw or "any" in raw:
        if len(raw) != 1:
            raise ValidationError(
                "Grupo composto em condicao_obrigatoria deve conter apenas uma chave ('all' ou 'any')."
            )
        combinator = "all" if "all" in raw else "any"
        items = raw[combinator]
        if not isinstance(items, list) or not items:
            raise ValidationError(
                f"O grupo '{combinator}' em condicao_obrigatoria deve ser uma lista não vazia."
            )
        children = tuple(parse_condition_spec(item, depth=depth + 1) for item in items)
        return CompositeConditionSpec(combinator=combinator, children=children)

    allowed_leaf_keys = {"field", "op", "value"}
    if set(raw.keys()) != allowed_leaf_keys:
        raise ValidationError(
            "Condição atômica deve conter exatamente as chaves {'field', 'op', 'value'}."
        )
    field = raw["field"]
    op = raw["op"]
    value = raw["value"]

    if not isinstance(field, str) or not FIELD_REF_RE.fullmatch(field):
        raise ValidationError(f"Identificador de campo inválido em condicao_obrigatoria: {field!r}.")
    if op not in ALLOWED_CONDITION_OPS:
        raise ValidationError(
            f"Operador {op!r} inválido em condicao_obrigatoria. Permitidos: {sorted(ALLOWED_CONDITION_OPS)}."
        )
    if op in {"in", "not_in"}:
        if not isinstance(value, list) or not value or any(isinstance(v, (dict, list)) for v in value):
            raise ValidationError(f"Operador '{op}' exige uma lista não vazia de valores escalares.")
    elif op == "is_present":
        if not isinstance(value, bool):
            raise ValidationError("Operador 'is_present' exige valor booleano (true/false).")
    elif isinstance(value, (dict, list)) or value is None:
        raise ValidationError(f"Operador '{op}' exige um valor escalar não nulo.")

    return LeafConditionSpec(field=field, op=op, value=value)


def parse_validation_spec(raw: Any, *, depth: int = 0) -> DeclarativeSpecNode:
    """Valida e converte um JSON de `validacao` em árvore Composite segura."""
    if depth > 5:
        raise ValidationError("validacao excede a profundidade máxima de composição (5).")
    if not isinstance(raw, dict) or not raw:
        raise ValidationError("validacao deve ser um objeto JSON não vazio.")

    _reject_forbidden_keys(raw, "validacao")

    if "all" in raw or "any" in raw:
        if len(raw) != 1:
            raise ValidationError(
                "Grupo composto em validacao deve conter apenas uma chave ('all' ou 'any')."
            )
        combinator = "all" if "all" in raw else "any"
        items = raw[combinator]
        if not isinstance(items, list) or not items:
            raise ValidationError(
                f"O grupo '{combinator}' em validacao deve ser uma lista não vazia."
            )
        children = tuple(parse_validation_spec(item, depth=depth + 1) for item in items)
        return CompositeValidationSpec(combinator=combinator, children=children)

    op = raw.get("op")
    if op not in ALLOWED_VALIDATION_OPS:
        raise ValidationError(
            f"Operador {op!r} inválido em validacao. Permitidos: {sorted(ALLOWED_VALIDATION_OPS)}."
        )

    extra_keys = set(raw.keys()) - {"op", "value", "field"}
    if extra_keys:
        raise ValidationError(f"Chaves desconhecidas em validacao: {sorted(extra_keys)}.")

    if op in {"gt", "gte", "lt", "lte", "max_length"}:
        val = raw.get("value")
        if isinstance(val, bool) or not isinstance(val, (int, float)) or "field" in raw:
            raise ValidationError(f"Operador '{op}' exige 'value' numérico e não aceita 'field'.")
        return LeafValidationSpec(op=op, value=val)

    if op in {"gte_field", "lte_field", "gte_field_if_present", "lte_field_if_present"}:
        ref = raw.get("field")
        if not isinstance(ref, str) or not FIELD_REF_RE.fullmatch(ref) or "value" in raw:
            raise ValidationError(
                f"Operador '{op}' exige 'field' válido e não aceita 'value'."
            )
        return LeafValidationSpec(op=op, field=ref)

    if op == "lte_today":
        val = raw.get("value")
        if not isinstance(val, bool) or "field" in raw:
            raise ValidationError("Operador 'lte_today' exige 'value' booleano.")
        return LeafValidationSpec(op=op, value=val)

    raise ValidationError(f"Operador não suportado: {op!r}.")  # pragma: no cover
