"""Testes de recuperação de senha (RF09, RN03, RN04) e alteração voluntária (RF04)."""

from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from users.models import AuditoriaSeguranca, NivelAcesso, TokenRecuperacaoSenha

from .helpers import DEFAULT_PASSWORD, create_user, ensure_official_sectors


class PasswordRecoveryAndChangeTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.user = create_user(
            matricula="REC-001",
            nome="Usuário Recuperação",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["SEBRAE"],
            pergunta="Qual sua cor favorita?",
            resposta="Azul Marinho",
        )

    def test_recovery_full_flow_single_use_and_session_revocation(self):
        # Faz login antes para gerar uma sessão ativa que deverá ser revogada após redefinição
        login_resp = self.client.post(
            "/api/v1/login/",
            {"matricula": "REC-001", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        old_access = login_resp.data["access"]
        old_refresh = login_resp.data["refresh"]

        # Etapa 1: pergunta (jamais retorna resposta ou hash)
        r_q = self.client.post("/api/v1/recuperar-senha/pergunta/", {"matricula": "REC-001"}, format="json")
        self.assertEqual(r_q.status_code, 200)
        self.assertEqual(set(r_q.data.keys()), {"pergunta"})

        # Etapa 2: resposta com normalização de espaços e maiúsculas
        r_v = self.client.post(
            "/api/v1/recuperar-senha/verificar/",
            {"matricula": "REC-001", "resposta": "  azul   MARINHO "},
            format="json",
        )
        self.assertEqual(r_v.status_code, 200)
        reset_token = r_v.data["token"]

        # Etapa 3: redefinição com confirmação
        r_reset = self.client.post(
            "/api/v1/recuperar-senha/redefinir/",
            {
                "token": reset_token,
                "nova_senha": "NovaSenhaRec9!",
                "confirmar_nova_senha": "NovaSenhaRec9!",
            },
            format="json",
        )
        self.assertEqual(r_reset.status_code, 200)

        # Reutilização do mesmo token deve falhar (uso único)
        r_reuse = self.client.post(
            "/api/v1/recuperar-senha/redefinir/",
            {
                "token": reset_token,
                "nova_senha": "OutraSenha9!",
                "confirmar_nova_senha": "OutraSenha9!",
            },
            format="json",
        )
        self.assertEqual(r_reuse.status_code, 400)

        # Sessões anteriores foram revogadas
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)
        self.client.credentials()
        self.assertEqual(
            self.client.post("/api/v1/token/refresh/", {"refresh": old_refresh}, format="json").status_code,
            401,
        )

        # Login com nova senha funciona
        r_login_new = self.client.post(
            "/api/v1/login/",
            {"matricula": "REC-001", "senha": "NovaSenhaRec9!"},
            format="json",
        )
        self.assertEqual(r_login_new.status_code, 200)
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="RECUPERACAO_REDEFINICAO", status="SUCESSO").exists()
        )

    def test_expired_and_tampered_recovery_tokens_are_rejected(self):
        r_v = self.client.post(
            "/api/v1/recuperar-senha/verificar/",
            {"matricula": "REC-001", "resposta": "Azul Marinho"},
            format="json",
        )
        token = r_v.data["token"]

        # Token adulterado
        r_tampered = self.client.post(
            "/api/v1/recuperar-senha/redefinir/",
            {"token": token + "x", "nova_senha": "NovaSenhaRec9!"},
            format="json",
        )
        self.assertEqual(r_tampered.status_code, 400)

        # Token expirado
        TokenRecuperacaoSenha.objects.filter(usuario=self.user, usado_em__isnull=True).update(
            expira_em=timezone.now() - timedelta(minutes=1)
        )
        r_exp = self.client.post(
            "/api/v1/recuperar-senha/redefinir/",
            {"token": token, "nova_senha": "NovaSenhaRec9!"},
            format="json",
        )
        self.assertEqual(r_exp.status_code, 400)

    @override_settings(
        SECURITY_POLICY={
            "PASSWORD_RESET_TOKEN_MINUTES": 5,
            "LOGIN_MAX_ATTEMPTS": 3,
            "LOGIN_ATTEMPT_WINDOW_SECONDS": 300,
            "SECURITY_LOCKOUT_SECONDS": 60,
        }
    )
    def test_recovery_answer_rate_limiting_blocks_brute_force(self):
        for _ in range(3):
            r = self.client.post(
                "/api/v1/recuperar-senha/verificar/",
                {"matricula": "REC-001", "resposta": "Verde"},
                format="json",
            )
            self.assertEqual(r.status_code, 400)

        r_locked = self.client.post(
            "/api/v1/recuperar-senha/verificar/",
            {"matricula": "REC-001", "resposta": "Azul Marinho"},
            format="json",
        )
        self.assertEqual(r_locked.status_code, 429)

    def test_authenticated_password_change_revokes_previous_sessions(self):
        login_resp = self.client.post(
            "/api/v1/login/",
            {"matricula": "REC-001", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        old_access = login_resp.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")

        # Senha atual errada
        r_wrong = self.client.post(
            "/api/v1/usuarios/alterar-senha/",
            {"senha_atual": "Errada1!", "nova_senha": "OutraSenha2@", "confirmar_nova_senha": "OutraSenha2@"},
            format="json",
        )
        self.assertEqual(r_wrong.status_code, 400)

        # Troca válida
        r_ok = self.client.post(
            "/api/v1/usuarios/alterar-senha/",
            {
                "senha_atual": DEFAULT_PASSWORD,
                "nova_senha": "OutraSenha2@",
                "confirmar_nova_senha": "OutraSenha2@",
            },
            format="json",
        )
        self.assertEqual(r_ok.status_code, 200)
        new_access = r_ok.data["access"]

        # Access antigo foi invalidado
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)

        # Novo access funciona
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 200)
