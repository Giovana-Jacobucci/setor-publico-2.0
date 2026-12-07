"""Políticas obrigatórias de proteção e sigilo dos registros do PROCON (RF37, RF41, RNF17, RN22)."""

from __future__ import annotations

from typing import Any, Iterable

from django.db.models import QuerySet

from .authorization import get_policy_for_user


def can_access_procon_records(user: Any) -> bool:
    """Verdadeiro apenas para Secretário, Gestor do PROCON e Colaborador do PROCON."""
    return get_policy_for_user(user).can_access_procon_records(user)


def filter_procon_records(
    user: Any,
    queryset: QuerySet,
    *,
    sector_code_field: str = "setor__codigo",
) -> QuerySet:
    """Remove registros do PROCON na origem da consulta quando o usuário não tem autorização."""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "ativo", False):
        return queryset.none()
    if getattr(user, "primeiro_acesso", False):
        return queryset.none()
    if can_access_procon_records(user):
        return queryset
    return queryset.exclude(**{sector_code_field: "PROCON"})


def mask_procon_sector_in_shared_history(user: Any, sector_codes: Iterable[str]) -> list[str]:
    """Filtra 'PROCON' de listas de setores atendidos/históricos para usuários externos (RNF17)."""
    can_see_procon = can_access_procon_records(user)
    visible = [
        code for code in sector_codes
        if can_see_procon or str(code).upper() != "PROCON"
    ]
    return sorted(set(visible))
