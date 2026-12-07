"""Autenticação JWT oficial com validação em tempo real do estado no PostgreSQL."""

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from users.models import Users


class CustomJWTAuthentication(JWTAuthentication):
    """Valida access tokens consultando o estado atual do usuário no banco a cada requisição.

    Garante invalidação imediata se:
    - O usuário foi desativado (`ativo=False`);
    - O `token_version` foi incrementado (troca/redefinição de senha, logout global, mudança de perfil/setor).
    """

    def get_user(self, validated_token):
        user_id = validated_token.get("user_id")
        token_version = validated_token.get("token_version")

        if not user_id:
            raise AuthenticationFailed("Token inválido.", code="invalid_token")

        try:
            user = Users.objects.select_related("id_setor").get(id_usuario=user_id)
        except Users.DoesNotExist:
            raise AuthenticationFailed("Usuário não encontrado.", code="user_not_found")

        if not user.ativo:
            raise AuthenticationFailed("Usuário desativado.", code="user_inactive")

        if token_version != user.token_version:
            raise AuthenticationFailed(
                "Sessão expirada ou revogada. Faça login novamente.",
                code="session_revoked",
            )

        return user
