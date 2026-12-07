"""Gerenciamento persistido de sessões JWT, rotação de refresh tokens e logout."""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from typing import Protocol

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import SessaoUsuario, Users


class TokenService(Protocol):
    """Contrato ISP para emissão, renovação e revogação de sessões JWT."""

    def issue_session(self, *, user: Users, ip_origem: str | None, user_agent: str) -> dict[str, str]: ...
    def refresh_session(self, *, raw_refresh: str, ip_origem: str | None, user_agent: str) -> dict[str, str]: ...
    def revoke_session(self, *, raw_refresh: str, motivo: str) -> Users | None: ...
    def revoke_all_user_sessions(self, *, user: Users, motivo: str) -> int: ...


class SessionService:
    """Implementação oficial com SimpleJWT + persistência em `sessoes_usuario`."""

    @transaction.atomic
    def issue_session(
        self,
        *,
        user: Users,
        ip_origem: str | None = None,
        user_agent: str = "",
    ) -> dict[str, str]:
        refresh = RefreshToken()
        refresh["user_id"] = user.id_usuario
        refresh["token_version"] = user.token_version
        refresh["primeiro_acesso"] = user.primeiro_acesso

        jti = str(refresh["jti"])
        exp_ts = int(refresh["exp"])
        expira_em = datetime.fromtimestamp(exp_ts, tz=dt_timezone.utc)

        SessaoUsuario.objects.create(
            usuario=user,
            jti_refresh=jti,
            token_version_emissao=user.token_version,
            ip_origem=ip_origem,
            user_agent=(user_agent or "")[:255],
            expira_em=expira_em,
        )

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }

    @transaction.atomic
    def refresh_session(
        self,
        *,
        raw_refresh: str,
        ip_origem: str | None = None,
        user_agent: str = "",
    ) -> tuple[Users, dict[str, str]]:
        try:
            token = RefreshToken(raw_refresh)
        except TokenError as exc:
            raise AuthenticationFailed("Refresh token inválido ou expirado.", code="invalid_refresh") from exc

        jti = str(token.get("jti") or "")
        user_id = token.get("user_id")
        if not jti or not user_id:
            raise AuthenticationFailed("Refresh token inválido.", code="invalid_refresh")

        sessao = (
            SessaoUsuario.objects.select_for_update(of=("self",))
            .select_related("usuario", "usuario__id_setor")
            .filter(jti_refresh=jti)
            .first()
        )
        if sessao is None or sessao.revogada or sessao.expira_em <= timezone.now():
            raise AuthenticationFailed("Sessão expirada ou revogada.", code="session_revoked")

        user = sessao.usuario
        if not user.ativo or token.get("token_version") != user.token_version:
            sessao.revogada = True
            sessao.revogada_em = timezone.now()
            sessao.motivo_revogacao = "usuario_inativo_ou_versao_alterada"
            sessao.save(update_fields=["revogada", "revogada_em", "motivo_revogacao"])
            raise AuthenticationFailed("Sessão invalidada.", code="session_revoked")

        # Rotação segura: revoga o refresh token consumido antes de emitir o novo par
        sessao.revogada = True
        sessao.revogada_em = timezone.now()
        sessao.motivo_revogacao = "rotacao_token"
        sessao.save(update_fields=["revogada", "revogada_em", "motivo_revogacao"])

        new_tokens = self.issue_session(user=user, ip_origem=ip_origem, user_agent=user_agent)
        return user, new_tokens

    @transaction.atomic
    def revoke_session(self, *, raw_refresh: str, motivo: str = "logout") -> Users | None:
        if not raw_refresh:
            return None
        try:
            token = RefreshToken(raw_refresh)
            jti = str(token.get("jti") or "")
        except TokenError:
            return None

        sessao = (
            SessaoUsuario.objects.select_for_update(of=("self",))
            .select_related("usuario")
            .filter(jti_refresh=jti, revogada=False)
            .first()
        )
        if sessao is None:
            return None

        sessao.revogada = True
        sessao.revogada_em = timezone.now()
        sessao.motivo_revogacao = motivo[:80]
        sessao.save(update_fields=["revogada", "revogada_em", "motivo_revogacao"])
        return sessao.usuario

    @transaction.atomic
    def revoke_all_user_sessions(self, *, user: Users, motivo: str = "revogacao_seguranca") -> int:
        now = timezone.now()
        updated = SessaoUsuario.objects.filter(usuario=user, revogada=False).update(
            revogada=True,
            revogada_em=now,
            motivo_revogacao=motivo[:80],
        )
        user.token_version += 1
        user.save(update_fields=["token_version", "atualizado_em"])
        return updated
