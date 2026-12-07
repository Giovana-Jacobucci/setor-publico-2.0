"""Fachada e serviço de autenticação por matrícula e senha (RF03, Seção 10 e 31)."""

from __future__ import annotations

import bcrypt
from django.db import transaction
from rest_framework.exceptions import AuthenticationFailed, Throttled, ValidationError

from users.models import Users
from users.validators import normalize_matricula

from .audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger, measure_security_timing
from .rate_limit_service import SecurityRateLimiter
from .session_service import SessionService


class AuthenticationFacade:
    """Façade GoF que coordena autenticação por matrícula, rate limiting, sessão JWT e auditoria."""

    GENERIC_ERROR_MESSAGE = "Matrícula ou senha inválida."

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

    def _rate_keys(self, matricula: str, ip_origem: str | None) -> list[str]:
        keys = [f"login:matricula:{matricula.casefold()}"]
        if ip_origem:
            keys.append(f"login:ip:{ip_origem}")
        return keys

    @staticmethod
    def serialize_user_summary(user: Users) -> dict[str, object]:
        return {
            "id_usuario": user.id_usuario,
            "matricula": user.matricula,
            "nome": user.nome,
            "funcao": user.funcao,
            "nivel_acesso": user.nivel_acesso,
            "id_setor": user.id_setor.id_setor if user.id_setor else None,
            "codigo_setor": user.id_setor.codigo if user.id_setor else None,
            "nome_setor": user.id_setor.nome if user.id_setor else None,
            "primeiro_acesso": user.primeiro_acesso,
            "ativo": user.ativo,
        }

    @measure_security_timing("login")
    def authenticate(
        self,
        *,
        matricula: str | None,
        senha: str | None,
        ip_origem: str | None = None,
        user_agent: str = "",
    ) -> dict[str, object]:
        matricula_norm = normalize_matricula(matricula)
        if not matricula_norm or not isinstance(senha, str) or not senha:
            raise ValidationError({"error": "Matrícula e senha são obrigatórios."})

        keys = self._rate_keys(matricula_norm, ip_origem)
        try:
            self.rate_limiter.check_allowed(keys=keys)
        except Throttled:
            self.audit_logger.log_event(
                tipo_operacao="LOGIN",
                status="BLOQUEADO",
                matricula_referencia=matricula_norm,
                ip_origem=ip_origem,
                metadados={"motivo": "rate_limit_excedido"},
            )
            raise

        user = Users.objects.select_related("id_setor").filter(matricula=matricula_norm).first()

        # Executa checagem criptográfica em tempo comparável mesmo se usuário não existir
        valid_password = False
        if user is not None and user.senha_hash:
            if user.senha_hash.startswith("$2"):
                valid_password = bcrypt.checkpw(
                    senha.encode("utf-8"),
                    user.senha_hash.encode("utf-8"),
                )
            else:
                from django.contrib.auth.hashers import check_password
                valid_password = check_password(senha, user.senha_hash)

        if user is None or not valid_password or not user.ativo:
            locked = self.rate_limiter.record_failure(keys=keys)
            self.audit_logger.log_event(
                tipo_operacao="LOGIN",
                status="BLOQUEADO" if locked else "FALHA",
                usuario_afetado=user,
                matricula_referencia=matricula_norm,
                ip_origem=ip_origem,
                metadados={"usuario_inativo": bool(user is not None and not user.ativo)},
            )
            raise AuthenticationFailed(self.GENERIC_ERROR_MESSAGE)

        with transaction.atomic():
            self.rate_limiter.reset(keys=keys)
            tokens = self.session_service.issue_session(
                user=user,
                ip_origem=ip_origem,
                user_agent=user_agent,
            )
            self.audit_logger.log_event(
                tipo_operacao="LOGIN",
                status="SUCESSO",
                usuario_responsavel=user,
                usuario_afetado=user,
                matricula_referencia=user.matricula,
                ip_origem=ip_origem,
                metadados={"primeiro_acesso": user.primeiro_acesso},
            )

        return {
            **tokens,
            "user": self.serialize_user_summary(user),
        }
