"""Camada de apresentação REST do módulo de autenticação e usuários (Parte 3)."""

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import (
    CanViewSectorUsers,
    IsActiveAuthenticatedAnyStage,
    IsFirstAccessCompleted,
)
from .serializers import UsersSerializer
from .services.audit_service import DatabaseSecurityAuditLogger, extract_client_ip
from .services.authentication_service import AuthenticationFacade
from .services.first_access_service import FirstAccessService
from .services.password_change_service import PasswordChangeService
from .services.password_recovery_service import PasswordRecoveryFacade
from .services.session_service import SessionService
from .services.user_service import UserService


class UsersCreateListView(generics.ListCreateAPIView):
    """Lista usuários conforme escopo (RF05–RF08) ou cadastra novo usuário pelo Secretário (RF02)."""

    serializer_class = UsersSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanViewSectorUsers]

    def get_queryset(self):
        return UserService().list_users(
            actor=self.request.user,
            search=self.request.query_params.get("search"),
            setor_param=self.request.query_params.get("setor"),
            ativo_param=self.request.query_params.get("ativo"),
            ordering=self.request.query_params.get("ordering"),
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        novo_usuario = UserService().create_user(
            actor=request.user,
            serializer=serializer,
            ip_origem=extract_client_ip(request),
        )
        out = self.get_serializer(novo_usuario)
        headers = self.get_success_headers(out.data)
        return Response(out.data, status=status.HTTP_201_CREATED, headers=headers)


class UsersRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """Consulta, atualização restrita de dados cadastrais básicos ou exclusão/desativação (RF28)."""

    serializer_class = UsersSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get_queryset(self):
        from .models import NivelAcesso, Users

        usuario = self.request.user
        if usuario.nivel_acesso == NivelAcesso.SECRETARIO:
            return Users.objects.select_related("id_setor").all()
        if usuario.nivel_acesso == NivelAcesso.GESTOR and usuario.id_setor_id:
            return Users.objects.select_related("id_setor").filter(id_setor_id=usuario.id_setor_id)
        return Users.objects.select_related("id_setor").filter(id_usuario=usuario.id_usuario)

    def update(self, request, *args, **kwargs):
        alvo = self.get_object()
        if "senha" in request.data or "senha_hash" in request.data:
            return Response(
                {"error": "A senha só pode ser alterada pelo próprio usuário."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Somente o próprio usuário altera nome/função em sua conta (ou Secretário dados básicos não privilegiados)
        if alvo.id_usuario != request.user.id_usuario and request.user.nivel_acesso != "Secretário":
            return Response(
                {"error": "Você não tem permissão para alterar dados de outro usuário."},
                status=status.HTTP_403_FORBIDDEN,
            )

        permitidos = {"nome", "funcao"}
        proibidos = set(request.data.keys()) - permitidos
        if proibidos:
            return Response(
                {"error": "Você não tem permissão para alterar estes atributos."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        alvo = self.get_object()
        result = UserService().delete_or_deactivate_user(
            actor=request.user,
            target=alvo,
            ip_origem=extract_client_ip(request),
        )
        if result["status_code"] == status.HTTP_204_NO_CONTENT:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(
            {"message": result["message"], "acao": result["acao"]},
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    """Retorna os dados atuais do usuário autenticado a partir do PostgreSQL."""

    permission_classes = [IsAuthenticated, IsActiveAuthenticatedAnyStage]

    def get(self, request):
        return Response(AuthenticationFacade.serialize_user_summary(request.user))


class CustomLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        payload = AuthenticationFacade().authenticate(
            matricula=request.data.get("matricula"),
            senha=request.data.get("senha"),
            ip_origem=extract_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(payload, status=status.HTTP_200_OK)


class TokenRefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        if not raw_refresh:
            return Response(
                {"error": "Refresh token é obrigatório."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user, tokens = SessionService().refresh_session(
            raw_refresh=raw_refresh,
            ip_origem=extract_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            {
                **tokens,
                "user": AuthenticationFacade.serialize_user_summary(user),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated, IsActiveAuthenticatedAnyStage]

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        revoke_all = bool(request.data.get("todas_sessoes", False))
        session_svc = SessionService()
        audit_svc = DatabaseSecurityAuditLogger()

        if revoke_all:
            session_svc.revoke_all_user_sessions(user=request.user, motivo="logout_global")
        else:
            session_svc.revoke_session(raw_refresh=raw_refresh, motivo="logout")

        audit_svc.log_event(
            tipo_operacao="LOGOUT",
            status="SUCESSO",
            usuario_responsavel=request.user,
            usuario_afetado=request.user,
            matricula_referencia=request.user.matricula,
            ip_origem=extract_client_ip(request),
            metadados={"todas_sessoes": revoke_all},
        )
        return Response({"message": "Logout realizado com sucesso."}, status=status.HTTP_200_OK)


class PrimeiroAcessoView(APIView):
    permission_classes = [IsAuthenticated, IsActiveAuthenticatedAnyStage]

    def post(self, request):
        result = FirstAccessService().complete_first_access(
            user=request.user,
            pergunta_seguranca=request.data.get("pergunta_seguranca"),
            resposta_seguranca=request.data.get("resposta_seguranca"),
            nova_senha=request.data.get("nova_senha"),
            confirmar_nova_senha=request.data.get("confirmar_nova_senha"),
            ip_origem=extract_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(result, status=status.HTTP_200_OK)


class AlterarSenhaPropriaView(APIView):
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def post(self, request):
        result = PasswordChangeService().change_own_password(
            user=request.user,
            senha_atual=request.data.get("senha_atual"),
            nova_senha=request.data.get("nova_senha"),
            confirmar_nova_senha=request.data.get("confirmar_nova_senha"),
            ip_origem=extract_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(result, status=status.HTTP_200_OK)


class RecuperarSenhaPerguntaView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        result = PasswordRecoveryFacade().get_security_question(
            matricula=request.data.get("matricula"),
            ip_origem=extract_client_ip(request),
        )
        return Response(result, status=status.HTTP_200_OK)


class RecuperarSenhaVerificarView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        result = PasswordRecoveryFacade().verify_security_answer(
            matricula=request.data.get("matricula"),
            resposta=request.data.get("resposta"),
            ip_origem=extract_client_ip(request),
        )
        return Response(result, status=status.HTTP_200_OK)


class RecuperarSenhaRedefinirView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        result = PasswordRecoveryFacade().reset_password_with_token(
            token=request.data.get("token"),
            nova_senha=request.data.get("nova_senha"),
            confirmar_nova_senha=request.data.get("confirmar_nova_senha"),
            ip_origem=extract_client_ip(request),
        )
        return Response(result, status=status.HTTP_200_OK)
