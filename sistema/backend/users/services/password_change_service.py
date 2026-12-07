"""Serviço de alteração voluntária da própria senha (RF04, RN04, RNF10)."""

from __future__ import annotations

import bcrypt
from django.db import transaction
from rest_framework.exceptions import ValidationError

from users.models import Users
from users.validators import validar_senha

from .audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger
from .rate_limit_service import SecurityRateLimiter
from .session_service import SessionService


class PasswordChangeService:
    """Valida senha atual, aplica política RNF10, atualiza hash e revoga sessões anteriores."""

    def __init__(
        self,
        *,
        session_service: SessionService | None = None,
        rate_limiter: SecurityRateLimiter | None = None,
        audit_logger: SecurityAuditLogger | None = None,
    ) -> None:
        self.session_service = session_service or SessionService()
        self.rate_limiter = rate_limiter or SecurityRateLimiter()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()

    @transaction.atomic
    def change_own_password(
        self,
        *,
        user: Users,
        senha_atual: str | None,
        nova_senha: str | None,
        confirmar_nova_senha: str | None = None,
        ip_origem: str | None = None,
        user_agent: str = "",
    ) -> dict[str, object]:
        if not senha_atual or not nova_senha:
            raise ValidationError({"error": "Senha atual e nova senha são obrigatórias."})

        keys = [f"pwd_change:user:{user.id_usuario}"]
        if ip_origem:
            keys.append(f"pwd_change:ip:{ip_origem}")
        self.rate_limiter.check_allowed(keys=keys)

        locked_user = Users.objects.select_for_update().get(pk=user.pk)

        if not bcrypt.checkpw(senha_atual.encode("utf-8"), locked_user.senha_hash.encode("utf-8")):
            self.rate_limiter.record_failure(keys=keys)
            self.audit_logger.log_event(
                tipo_operacao="ALTERACAO_SENHA",
                status="FALHA",
                usuario_responsavel=locked_user,
                usuario_afetado=locked_user,
                matricula_referencia=locked_user.matricula,
                ip_origem=ip_origem,
                metadados={"motivo": "senha_atual_incorreta"},
            )
            raise ValidationError({"error": "Senha atual incorreta."})

        validar_senha(nova_senha)
        if confirmar_nova_senha is not None and nova_senha != confirmar_nova_senha:
            raise ValidationError({"error": "A nova senha e a confirmação não coincidem."})

        self.rate_limiter.reset(keys=keys)

        locked_user.senha_hash = bcrypt.hashpw(
            nova_senha.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        locked_user.save(update_fields=["senha_hash", "atualizado_em"])

        # Revoga todas as sessões anteriores e emite um novo par para a sessão atual
        self.session_service.revoke_all_user_sessions(
            user=locked_user,
            motivo="alteracao_senha",
        )
        new_tokens = self.session_service.issue_session(
            user=locked_user,
            ip_origem=ip_origem,
            user_agent=user_agent,
        )

        self.audit_logger.log_event(
            tipo_operacao="ALTERACAO_SENHA",
            status="SUCESSO",
            usuario_responsavel=locked_user,
            usuario_afetado=locked_user,
            matricula_referencia=locked_user.matricula,
            ip_origem=ip_origem,
        )

        return {
            "message": "Senha alterada com sucesso.",
            **new_tokens,
        }
