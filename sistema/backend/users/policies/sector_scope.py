"""Políticas reutilizáveis de segregação de acesso por setor (proteção contra IDOR)."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from sector.models import Sector
from users.models import NivelAcesso


def get_authorized_sectors(user: Any) -> QuerySet[Sector]:
    """Retorna exclusivamente os setores que o usuário autenticado pode consultar em detalhes."""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "ativo", False):
        return Sector.objects.none()
    if getattr(user, "primeiro_acesso", False):
        return Sector.objects.none()

    if user.nivel_acesso == NivelAcesso.SECRETARIO:
        return Sector.objects.filter(ativo=True).order_by("codigo")

    if user.nivel_acesso in {NivelAcesso.GESTOR, NivelAcesso.COLABORADOR} and user.id_setor_id:
        return Sector.objects.filter(pk=user.id_setor_id, ativo=True).order_by("codigo")

    return Sector.objects.none()


def scope_users_queryset(user: Any, queryset: QuerySet) -> QuerySet:
    """Restringe consulta gerencial de usuários conforme RF05, RF06 e matriz de permissões."""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "ativo", False):
        return queryset.none()
    if getattr(user, "primeiro_acesso", False):
        return queryset.none()

    if user.nivel_acesso == NivelAcesso.SECRETARIO:
        return queryset

    if user.nivel_acesso == NivelAcesso.GESTOR and user.id_setor_id:
        return queryset.filter(id_setor_id=user.id_setor_id)

    return queryset.none()


def scope_sector_queryset(user: Any, queryset: QuerySet, *, sector_field: str = "setor_id") -> QuerySet:
    """Restringe qualquer QuerySet setorial ao escopo autorizado do usuário."""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "ativo", False):
        return queryset.none()
    if getattr(user, "primeiro_acesso", False):
        return queryset.none()

    if user.nivel_acesso == NivelAcesso.SECRETARIO:
        return queryset

    if user.nivel_acesso in {NivelAcesso.GESTOR, NivelAcesso.COLABORADOR} and user.id_setor_id:
        return queryset.filter(**{sector_field: user.id_setor_id})

    return queryset.none()
