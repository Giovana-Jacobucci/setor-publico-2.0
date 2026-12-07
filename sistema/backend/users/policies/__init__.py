"""Políticas centralizadas de autorização, segregação por setor e sigilo PROCON."""

from .authorization import (
    AuthorizationPolicy,
    CollaboratorPolicy,
    ManagerPolicy,
    SecretaryPolicy,
    can_access_assistant,
    can_access_cross_indicators,
    can_configure_indicators,
    can_manage_users,
    can_view_sector,
    can_view_sector_users,
    get_policy_for_user,
)
from .procon_access import (
    can_access_procon_records,
    filter_procon_records,
    mask_procon_sector_in_shared_history,
)
from .sector_scope import (
    get_authorized_sectors,
    scope_sector_queryset,
    scope_users_queryset,
)

__all__ = [
    "AuthorizationPolicy",
    "SecretaryPolicy",
    "ManagerPolicy",
    "CollaboratorPolicy",
    "get_policy_for_user",
    "can_manage_users",
    "can_view_sector_users",
    "can_configure_indicators",
    "can_access_cross_indicators",
    "can_access_assistant",
    "can_view_sector",
    "can_access_procon_records",
    "filter_procon_records",
    "mask_procon_sector_in_shared_history",
    "get_authorized_sectors",
    "scope_users_queryset",
    "scope_sector_queryset",
]
