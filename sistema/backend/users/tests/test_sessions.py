"""Testes de gerenciamento de sessões JWT, rotação de refresh token e logout."""

from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import AuditoriaSeguranca, NivelAcesso, SessaoUsuario

from .helpers import DEFAULT_PASSWORD, create_user, ensure_official_sectors


class SessionManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.user = create_user(
            matricula="SES-001",
            nome="Usuário Sessão",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["PAT"],
        )

    def _login(self):
        resp = self.client.post(
            "/api/v1/login/",
            {"matricula": "SES-001", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        return resp.data["access"], resp.data["refresh"]

    def test_refresh_token_rotates_and_revokes_previous_refresh(self):
        _access, refresh1 = self._login()

        r_refresh = self.client.post("/api/v1/token/refresh/", {"refresh": refresh1}, format="json")
        self.assertEqual(r_refresh.status_code, 200)
        refresh2 = r_refresh.data["refresh"]
        self.assertNotEqual(refresh1, refresh2)

        # Reutilização do refresh token anterior é bloqueada
        r_reuse = self.client.post("/api/v1/token/refresh/", {"refresh": refresh1}, format="json")
        self.assertEqual(r_reuse.status_code, 401)

    def test_expired_refresh_token_is_rejected(self):
        expired_refresh = RefreshToken()
        expired_refresh["user_id"] = self.user.id_usuario
        expired_refresh["token_version"] = self.user.token_version
        expired_refresh.set_exp(lifetime=timedelta(seconds=-10))
        r = self.client.post("/api/v1/token/refresh/", {"refresh": str(expired_refresh)}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_logout_revokes_refresh_and_global_logout_revokes_access_token(self):
        access1, refresh1 = self._login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access1}")

        r_logout = self.client.post("/api/v1/logout/", {"refresh": refresh1}, format="json")
        self.assertEqual(r_logout.status_code, 200)
        self.assertEqual(
            self.client.post("/api/v1/token/refresh/", {"refresh": refresh1}, format="json").status_code,
            401,
        )
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="LOGOUT", status="SUCESSO").exists()
        )

        # Logout global também invalida access tokens já emitidos incrementando token_version
        access2, refresh2 = self._login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access2}")
        r_global = self.client.post(
            "/api/v1/logout/", {"refresh": refresh2, "todas_sessoes": True}, format="json"
        )
        self.assertEqual(r_global.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)
        self.assertFalse(SessaoUsuario.objects.filter(usuario=self.user, revogada=False).exists())
