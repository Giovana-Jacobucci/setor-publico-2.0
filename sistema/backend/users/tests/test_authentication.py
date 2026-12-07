"""Testes de configuração de ambiente e autenticação por matrícula/senha (Seções 30 e 39)."""

from datetime import timedelta
import json

from django.core.exceptions import ImproperlyConfigured
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from app.env_config import OFFICIAL_POSTGRES_ENGINE, build_sigdei_settings
from users.models import AuditoriaSeguranca, NivelAcesso

from .helpers import DEFAULT_PASSWORD, create_user, ensure_official_sectors


class EnvironmentConfigurationTest(SimpleTestCase):
    """Regressão da Parte 2: validação de ambiente PostgreSQL e segurança."""

    def _valid_env(self, **overrides):
        base = {
            "DJANGO_SECRET_KEY": "chave-super-segura-exclusiva-para-teste-de-validacao-123456",
            "DJANGO_DEBUG": "0",
            "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,sigdei.iracemapolis.sp.gov.br",
            "DB_ENGINE": OFFICIAL_POSTGRES_ENGINE,
            "DB_NAME": "sigdei",
            "DB_USER": "sigdei_app",
            "DB_PASSWORD": "senha_segura_teste",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "5432",
            "DJANGO_CORS_ALLOWED_ORIGINS": "https://sigdei.iracemapolis.sp.gov.br",
        }
        base.update(overrides)
        return base

    def test_active_database_connection_is_postgresql(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.assertEqual(connection.settings_dict["ENGINE"], OFFICIAL_POSTGRES_ENGINE)

    def test_sqlite_engine_is_rejected_without_fallback(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "Fallback para SQLite não é permitido"):
            build_sigdei_settings(self._valid_env(DB_ENGINE="django.db.backends.sqlite3"))

    def test_production_rejects_missing_secret_key_and_wildcard(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
            build_sigdei_settings(self._valid_env(DJANGO_DEBUG="0", DJANGO_SECRET_KEY=""))
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_ALLOWED_HOSTS"):
            build_sigdei_settings(self._valid_env(DJANGO_DEBUG="0", DJANGO_ALLOWED_HOSTS="*"))
        with self.assertRaisesMessage(ImproperlyConfigured, "postgres"):
            build_sigdei_settings(self._valid_env(DJANGO_DEBUG="0", DB_USER="postgres"))


class AuthenticationTests(TestCase):
    """Testes completos do fluxo de login, tokens JWT e proteção contra força bruta (Seção 39)."""

    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.user = create_user(
            matricula="00123",
            nome="Servidor Ativo",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["BP"],
        )
        self.inactive_user = create_user(
            matricula="00999",
            nome="Servidor Inativo",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["BP"],
            ativo=False,
        )

    def test_login_valid_preserves_leading_zeros_and_omits_hashes(self):
        resp = self.client.post(
            "/api/v1/login/",
            {"matricula": " 00123 ", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        self.assertEqual(resp.data["user"]["matricula"], "00123")
        raw = json.dumps(resp.data)
        self.assertNotIn("senha_hash", raw)
        self.assertNotIn("resposta_seguranca_hash", raw)
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(
                tipo_operacao="LOGIN", status="SUCESSO", usuario_afetado=self.user
            ).exists()
        )

    def test_login_failures_return_generic_message_without_user_enumeration(self):
        r_wrong_pwd = self.client.post(
            "/api/v1/login/",
            {"matricula": "00123", "senha": "Errada1!"},
            format="json",
        )
        r_missing_user = self.client.post(
            "/api/v1/login/",
            {"matricula": "INEXISTENTE", "senha": "Errada1!"},
            format="json",
        )
        r_inactive = self.client.post(
            "/api/v1/login/",
            {"matricula": "00999", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(r_wrong_pwd.status_code, 401)
        self.assertEqual(r_missing_user.status_code, 401)
        self.assertEqual(r_inactive.status_code, 401)
        self.assertEqual(r_wrong_pwd.data["detail"], r_missing_user.data["detail"])
        self.assertEqual(r_wrong_pwd.data["detail"], r_inactive.data["detail"])

    def test_login_missing_or_invalid_payload(self):
        r_empty = self.client.post("/api/v1/login/", {}, format="json")
        self.assertEqual(r_empty.status_code, 400)

        r_bad_type = self.client.post(
            "/api/v1/login/", {"matricula": "00123", "senha": 12345}, format="json"
        )
        self.assertEqual(r_bad_type.status_code, 400)

    def test_access_token_valid_tampered_and_expired(self):
        login_resp = self.client.post(
            "/api/v1/login/",
            {"matricula": "00123", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        access = login_resp.data["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_ok = self.client.get("/api/v1/usuarios/me/")
        self.assertEqual(me_ok.status_code, 200)
        self.assertEqual(me_ok.data["matricula"], "00123")

        # Token adulterado
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access[:-4]}XXXX")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)

        # Token expirado
        expired_refresh = RefreshToken()
        expired_refresh["user_id"] = self.user.id_usuario
        expired_refresh["token_version"] = self.user.token_version
        expired_access = expired_refresh.access_token
        expired_access.set_exp(lifetime=timedelta(seconds=-10))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(expired_access)}")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)

    @override_settings(
        SECURITY_POLICY={
            "PASSWORD_RESET_TOKEN_MINUTES": 5,
            "LOGIN_MAX_ATTEMPTS": 3,
            "LOGIN_ATTEMPT_WINDOW_SECONDS": 300,
            "SECURITY_LOCKOUT_SECONDS": 60,
        }
    )
    def test_login_rate_limiting_blocks_after_max_attempts_with_429(self):
        for _ in range(3):
            r = self.client.post(
                "/api/v1/login/",
                {"matricula": "00123", "senha": "Errada1!"},
                format="json",
            )
            self.assertEqual(r.status_code, 401)

        # Mesmo com senha correta, o bloqueio temporário retorna 429
        r_blocked = self.client.post(
            "/api/v1/login/",
            {"matricula": "00123", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(r_blocked.status_code, 429)
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="LOGIN", status="BLOQUEADO").exists()
        )
