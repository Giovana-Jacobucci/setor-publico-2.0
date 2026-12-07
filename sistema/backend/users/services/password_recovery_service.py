"""Fachada e repositório seguro de recuperação de senha via frase de segurança (RF09, RN03, RN04)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Protocol

import bcrypt
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from users.models import TokenRecuperacaoSenha, Users
from users.validators import normalize_matricula, normalize_security_answer, validar_senha

from .audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger, measure_security_timing
from .rate_limit_service import SecurityRateLimiter
from .session_service import SessionService


class PasswordRecoveryTokenStore(Protocol):
    """Contrato ISP para emissão e consumo atômico de uso único do token de recuperação."""

    def issue_token(self, *, user: Users) -> str: ...
    def consume_token(self, *, raw_token: str) -> Users: ...


class DatabaseRecoveryTokenStore:
    """Armazena apenas o hash SHA-256 de tokens aleatórios com expiração e consumo atômico."""

    @staticmethod
    def _hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def _ttl_minutes() -> int:
        cfg = getattr(settings, "SECURITY_POLICY", {})
        return int(cfg.get("PASSWORD_RESET_TOKEN_MINUTES", 5))

    @transaction.atomic
    def issue_token(self, *, user: Users) -> str:
        # Invalida tokens anteriores ainda não utilizados do mesmo usuário
        TokenRecuperacaoSenha.objects.filter(usuario=user, usado_em__isnull=True).update(
            usado_em=timezone.now()
        )
        raw_token = secrets.token_urlsafe(32)
        TokenRecuperacaoSenha.objects.create(
            usuario=user,
            token_hash=self._hash_token(raw_token),
            expira_em=timezone.now() + timedelta(minutes=self._ttl_minutes()),
        )
        return raw_token

    @transaction.atomic
    def consume_token(self, *, raw_token: str) -> Users:
        token_hash = self._hash_token(raw_token)
        now = timezone.now()
        record = (
            TokenRecuperacaoSenha.objects.select_for_update(of=("self",))
            .select_related("usuario")
            .filter(token_hash=token_hash)
            .first()
        )
        if record is None or record.usado_em is not None:
            raise ValidationError({"error": "Token de recuperação inválido ou já utilizado."})
        if record.expira_em <= now:
            raise ValidationError({"error": "O prazo para recuperação expirou."})

        # Marca uso imediatamente dentro da transação com lock de linha (previne corrida simultânea)
        updated = TokenRecuperacaoSenha.objects.filter(
            pk=record.pk,
            usado_em__isnull=True,
            expira_em__gt=now,
        ).update(usado_em=now)
        if updated != 1:
            raise ValidationError({"error": "Token de recuperação inválido ou já utilizado."})

        if not record.usuario.ativo:
            raise ValidationError({"error": "Usuário desativado não pode redefinir a senha."})

        return record.usuario


class PasswordRecoveryFacade:
    """Façade GoF para as etapas oficiais da recuperação exclusiva por frase de segurança."""

    def __init__(
        self,
        *,
        token_store: PasswordRecoveryTokenStore | None = None,
        session_service: SessionService | None = None,
        rate_limiter: SecurityRateLimiter | None = None,
        audit_logger: SecurityAuditLogger | None = None,
    ) -> None:
        self.token_store = token_store or DatabaseRecoveryTokenStore()
        self.session_service = session_service or SessionService()
        self.rate_limiter = rate_limiter or SecurityRateLimiter()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()

    @measure_security_timing("recovery_question")
    def get_security_question(self, *, matricula: str | None, ip_origem: str | None = None) -> dict[str, str]:
        matricula_norm = normalize_matricula(matricula)
        if not matricula_norm:
            raise ValidationError({"error": "Informe a matrícula."})

        keys = [f"rec_question:matricula:{matricula_norm.casefold()}"]
        if ip_origem:
            keys.append(f"rec_question:ip:{ip_origem}")
        self.rate_limiter.check_allowed(keys=keys)

        user = Users.objects.filter(matricula=matricula_norm, ativo=True).first()
        if user is None or not user.pergunta_seguranca or not user.resposta_seguranca_hash:
            self.rate_limiter.record_failure(keys=keys)
            self.audit_logger.log_event(
                tipo_operacao="RECUPERACAO_SOLICITACAO",
                status="FALHA",
                usuario_afetado=user,
                matricula_referencia=matricula_norm,
                ip_origem=ip_origem,
            )
            if user is None:
                raise NotFound({"error": "Não foi possível iniciar a recuperação para os dados informados."})
            raise ValidationError(
                {"error": "Este usuário ainda não cadastrou uma pergunta de segurança."}
            )

        self.audit_logger.log_event(
            tipo_operacao="RECUPERACAO_SOLICITACAO",
            status="SUCESSO",
            usuario_afetado=user,
            matricula_referencia=matricula_norm,
            ip_origem=ip_origem,
        )
        return {"pergunta": user.pergunta_seguranca}

    @measure_security_timing("recovery_verify")
    def verify_security_answer(
        self,
        *,
        matricula: str | None,
        resposta: str | None,
        ip_origem: str | None = None,
    ) -> dict[str, str]:
        matricula_norm = normalize_matricula(matricula)
        resposta_norm = normalize_security_answer(resposta)
        if not matricula_norm or not resposta_norm:
            raise ValidationError({"error": "Matrícula e resposta são obrigatórias."})

        keys = [f"rec_verify:matricula:{matricula_norm.casefold()}"]
        if ip_origem:
            keys.append(f"rec_verify:ip:{ip_origem}")
        self.rate_limiter.check_allowed(keys=keys)

        user = Users.objects.filter(matricula=matricula_norm, ativo=True).first()
        correta = False
        if user is not None and user.resposta_seguranca_hash:
            correta = bcrypt.checkpw(
                resposta_norm.encode("utf-8"),
                user.resposta_seguranca_hash.encode("utf-8"),
            )

        if user is None or not correta:
            locked = self.rate_limiter.record_failure(keys=keys)
            self.audit_logger.log_event(
                tipo_operacao="RECUPERACAO_VERIFICACAO",
                status="BLOQUEADO" if locked else "FALHA",
                usuario_afetado=user,
                matricula_referencia=matricula_norm,
                ip_origem=ip_origem,
            )
            raise ValidationError({"error": "Dados ou resposta incorretos."})

        with transaction.atomic():
            self.rate_limiter.reset(keys=keys)
            raw_token = self.token_store.issue_token(user=user)
            self.audit_logger.log_event(
                tipo_operacao="RECUPERACAO_VERIFICACAO",
                status="SUCESSO",
                usuario_afetado=user,
                matricula_referencia=user.matricula,
                ip_origem=ip_origem,
            )

        return {
            "message": "Resposta verificada com sucesso.",
            "token": raw_token,
        }

    @measure_security_timing("recovery_reset")
    @transaction.atomic
    def reset_password_with_token(
        self,
        *,
        token: str | None,
        nova_senha: str | None,
        confirmar_nova_senha: str | None = None,
        ip_origem: str | None = None,
    ) -> dict[str, str]:
        raw_token = str(token or "").strip()
        if not raw_token or not nova_senha:
            raise ValidationError({"error": "Token e nova senha são obrigatórios."})

        keys = []
        if ip_origem:
            keys.append(f"rec_reset:ip:{ip_origem}")
            self.rate_limiter.check_allowed(keys=keys)

        validar_senha(nova_senha)
        if confirmar_nova_senha is not None and nova_senha != confirmar_nova_senha:
            raise ValidationError({"error": "A nova senha e a confirmação não coincidem."})

        try:
            user = self.token_store.consume_token(raw_token=raw_token)
        except ValidationError:
            if keys:
                self.rate_limiter.record_failure(keys=keys)
            self.audit_logger.log_event(
                tipo_operacao="RECUPERACAO_REDEFINICAO",
                status="FALHA",
                ip_origem=ip_origem,
            )
            raise

        user.senha_hash = bcrypt.hashpw(
            nova_senha.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        user.save(update_fields=["senha_hash", "atualizado_em"])

        self.session_service.revoke_all_user_sessions(
            user=user,
            motivo="redefinicao_recuperacao",
        )
        self.audit_logger.log_event(
            tipo_operacao="RECUPERACAO_REDEFINICAO",
            status="SUCESSO",
            usuario_responsavel=user,
            usuario_afetado=user,
            matricula_referencia=user.matricula,
            ip_origem=ip_origem,
        )
        return {"message": "Senha redefinida com sucesso."}
