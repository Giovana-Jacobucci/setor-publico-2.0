"""Matriz centralizada de permissões de negócio do SIGDEI (Padrão Strategy + Negação por Padrão).

Perfis oficiais vigentes:
- Secretário
- Gestor
- Colaborador

Superusuários técnicos do Django (`is_superuser` / `is_staff`) não recebem
permissões de negócio automaticamente caso não possuam um perfil válido ativo.
"""

from __future__ import annotations

from typing import Any, Protocol

from users.models import NivelAcesso


def _is_active_authenticated(user: Any) -> bool:
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and getattr(user, "ativo", False)
        and not getattr(user, "primeiro_acesso", False)
    )


def _user_sector_id(user: Any) -> int | None:
    return getattr(user, "id_setor_id", None)


def _user_sector_code(user: Any) -> str | None:
    setor = getattr(user, "id_setor", None)
    return getattr(setor, "codigo", None) if setor else None


class AuthorizationPolicy(Protocol):
    """Contrato Strategy para regras de autorização por perfil de negócio."""

    def can_manage_users(self, user: Any) -> bool: ...
    def can_view_all_users(self, user: Any) -> bool: ...
    def can_view_sector_users(self, user: Any) -> bool: ...
    def can_view_sector(self, user: Any, sector_id: int | None) -> bool: ...
    def can_configure_indicators(self, user: Any, sector_id: int | None = None) -> bool: ...
    def can_access_cross_indicators(self, user: Any) -> bool: ...
    def can_access_assistant(self, user: Any) -> bool: ...
    def can_access_procon_records(self, user: Any) -> bool: ...


class DenyAllPolicy:
    """Estratégia padrão de negação por padrão (Fail-Closed)."""

    def can_manage_users(self, user: Any) -> bool: return False
    def can_view_all_users(self, user: Any) -> bool: return False
    def can_view_sector_users(self, user: Any) -> bool: return False
    def can_view_sector(self, user: Any, sector_id: int | None) -> bool: return False
    def can_configure_indicators(self, user: Any, sector_id: int | None = None) -> bool: return False
    def can_access_cross_indicators(self, user: Any) -> bool: return False
    def can_access_assistant(self, user: Any) -> bool: return False
    def can_access_procon_records(self, user: Any) -> bool: return False


class SecretaryPolicy:
    """Política oficial do perfil Secretário (Seção 7.1 e Matriz Seção 8)."""

    def can_manage_users(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_view_all_users(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_view_sector_users(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_view_sector(self, user: Any, sector_id: int | None) -> bool:
        return _is_active_authenticated(user) and sector_id is not None

    def can_configure_indicators(self, user: Any, sector_id: int | None = None) -> bool:
        return _is_active_authenticated(user)

    def can_access_cross_indicators(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_access_assistant(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_access_procon_records(self, user: Any) -> bool:
        return _is_active_authenticated(user)


class ManagerPolicy:
    """Política oficial do perfil Gestor (Seção 7.2 e Matriz Seção 8)."""

    def can_manage_users(self, user: Any) -> bool:
        return False

    def can_view_all_users(self, user: Any) -> bool:
        return False

    def can_view_sector_users(self, user: Any) -> bool:
        return _is_active_authenticated(user) and _user_sector_id(user) is not None

    def can_view_sector(self, user: Any, sector_id: int | None) -> bool:
        own = _user_sector_id(user)
        return _is_active_authenticated(user) and own is not None and own == sector_id

    def can_configure_indicators(self, user: Any, sector_id: int | None = None) -> bool:
        if not _is_active_authenticated(user) or _user_sector_id(user) is None:
            return False
        if _user_sector_code(user) == "PROCON":
            return False
        if sector_id is None:
            return True
        return _user_sector_id(user) == sector_id

    def can_access_cross_indicators(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_access_assistant(self, user: Any) -> bool:
        return _is_active_authenticated(user)

    def can_access_procon_records(self, user: Any) -> bool:
        return _is_active_authenticated(user) and _user_sector_code(user) == "PROCON"


class CollaboratorPolicy:
    """Política oficial do perfil Colaborador (Seção 7.3 e Matriz Seção 8)."""

    def can_manage_users(self, user: Any) -> bool:
        return False

    def can_view_all_users(self, user: Any) -> bool:
        return False

    def can_view_sector_users(self, user: Any) -> bool:
        return False

    def can_view_sector(self, user: Any, sector_id: int | None) -> bool:
        own = _user_sector_id(user)
        return _is_active_authenticated(user) and own is not None and own == sector_id

    def can_configure_indicators(self, user: Any, sector_id: int | None = None) -> bool:
        return False

    def can_access_cross_indicators(self, user: Any) -> bool:
        return False

    def can_access_assistant(self, user: Any) -> bool:
        return False

    def can_access_procon_records(self, user: Any) -> bool:
        return _is_active_authenticated(user) and _user_sector_code(user) == "PROCON"


_POLICY_REGISTRY: dict[str, AuthorizationPolicy] = {
    NivelAcesso.SECRETARIO: SecretaryPolicy(),
    NivelAcesso.GESTOR: ManagerPolicy(),
    NivelAcesso.COLABORADOR: CollaboratorPolicy(),
}
_DENY_ALL = DenyAllPolicy()


def get_policy_for_user(user: Any) -> AuthorizationPolicy:
    """Retorna a estratégia de autorização correspondente ao perfil oficial do usuário."""
    if not _is_active_authenticated(user):
        return _DENY_ALL
    return _POLICY_REGISTRY.get(getattr(user, "nivel_acesso", ""), _DENY_ALL)


def can_manage_users(user: Any) -> bool:
    return get_policy_for_user(user).can_manage_users(user)


def can_view_all_users(user: Any) -> bool:
    return get_policy_for_user(user).can_view_all_users(user)


def can_view_sector_users(user: Any) -> bool:
    return get_policy_for_user(user).can_view_sector_users(user)


def can_view_sector(user: Any, sector: Any) -> bool:
    sector_id = getattr(sector, "id_setor", sector)
    return get_policy_for_user(user).can_view_sector(user, sector_id)


def can_configure_indicators(user: Any, sector: Any = None) -> bool:
    sector_id = getattr(sector, "id_setor", sector) if sector is not None else None
    return get_policy_for_user(user).can_configure_indicators(user, sector_id)


def can_access_cross_indicators(user: Any) -> bool:
    return get_policy_for_user(user).can_access_cross_indicators(user)


def can_access_assistant(user: Any) -> bool:
    return get_policy_for_user(user).can_access_assistant(user)
