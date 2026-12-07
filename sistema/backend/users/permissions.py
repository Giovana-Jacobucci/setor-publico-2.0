"""Permission classes DRF alinhadas à Matriz Oficial de Permissões do SIGDEI (Seção 8)."""

from rest_framework.permissions import BasePermission

from .policies import (
    can_access_assistant,
    can_access_cross_indicators,
    can_access_procon_records,
    can_configure_indicators,
    can_manage_users,
    can_view_sector_users,
)
from .policies.authorization import _is_active_authenticated


class IsFirstAccessCompleted(BasePermission):
    """Bloqueia qualquer módulo funcional enquanto o usuário não concluir o primeiro acesso."""

    code = "first_access_required"
    message = "Conclua a configuração de primeiro acesso antes de utilizar o sistema."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and getattr(user, "is_authenticated", False)
            and getattr(user, "ativo", False)
            and not getattr(user, "primeiro_acesso", False)
        )


class IsSecretario(BasePermission):
    message = "Apenas o Secretário pode realizar esta operação."

    def has_permission(self, request, view):
        return can_manage_users(request.user)


class CanManageUsers(BasePermission):
    message = "Apenas o Secretário pode cadastrar ou excluir usuários."

    def has_permission(self, request, view):
        return can_manage_users(request.user)


class CanViewSectorUsers(BasePermission):
    message = "Você não possui permissão para consultar a listagem gerencial de usuários."

    def has_permission(self, request, view):
        return can_view_sector_users(request.user)


class IsSecretarioOrGestor(BasePermission):
    message = "Operação restrita ao Secretário e aos Gestores."

    def has_permission(self, request, view):
        return can_access_cross_indicators(request.user)


class CanConfigureIndicators(BasePermission):
    message = "Você não possui permissão para configurar indicadores deste setor."

    def has_permission(self, request, view):
        return can_configure_indicators(request.user)


class CanAccessCrossIndicators(BasePermission):
    message = "Indicadores cruzados são restritos ao Secretário e aos Gestores."

    def has_permission(self, request, view):
        return can_access_cross_indicators(request.user)


class CanAccessAssistant(BasePermission):
    message = "O Assistente GAFIA é restrito ao Secretário e aos Gestores."

    def has_permission(self, request, view):
        return can_access_assistant(request.user)


class CanAccessProconRecords(BasePermission):
    message = "Registros do PROCON são restritos ao Secretário e aos usuários do PROCON."

    def has_permission(self, request, view):
        return can_access_procon_records(request.user)


class IsActiveAuthenticatedAnyStage(BasePermission):
    """Permite acesso autenticado apenas durante o fluxo de primeiro acesso/me/logout."""

    message = "Autenticação ativa necessária."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and getattr(user, "is_authenticated", False)
            and getattr(user, "ativo", False)
        )


# Aliases de compatibilidade sem reintroduzir Administrador ou RN26
IsSecretarioOuGestor = IsSecretarioOrGestor
_ = _is_active_authenticated
