"""Testes do fluxo obrigatório de Primeiro Acesso (Seção 12 e 40)."""

import bcrypt
from django.test import TestCase
from rest_framework.test import APIClient

from users.models import AuditoriaSeguranca, NivelAcesso

from .helpers import DEFAULT_PASSWORD, create_user, ensure_official_sectors


class FirstAccessTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.pending_user = create_user(
            matricula="PA-001",
            nome="Usuário Primeiro Acesso",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=self.sectors["SEBRAE"],
            primeiro_acesso=True,
        )

    def _login_pending(self):
        resp = self.client.post(
            "/api/v1/login/",
            {"matricula": "PA-001", "senha": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["user"]["primeiro_acesso"])
        return resp.data["access"]

    def test_pending_first_access_blocks_normal_endpoints_in_backend(self):
        access = self._login_pending()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # Tentativa de ignorar tela de primeiro acesso acessando módulos diretamente
        for endpoint in ("/api/v1/usuarios/", "/api/v1/setores/", "/api/v1/indicadores/"):
            r = self.client.get(endpoint)
            self.assertEqual(r.status_code, 403, f"Esperado 403 em {endpoint}, recebido {r.status_code}")

        # Pode consultar /me/ para saber que está pendente
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 200)

    def test_first_access_validates_fields_and_forbids_reusing_initial_password(self):
        access = self._login_pending()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # Senha divergente da confirmação
        r_div = self.client.post(
            "/api/v1/usuarios/primeiro-acesso/",
            {
                "pergunta_seguranca": "Qual sua cidade?",
                "resposta_seguranca": "Iracemápolis",
                "nova_senha": "NovaSenha2@",
                "confirmar_nova_senha": "OutraSenha2@",
            },
            format="json",
        )
        self.assertEqual(r_div.status_code, 400)

        # Tentativa de manter a mesma senha temporária inicial
        r_same = self.client.post(
            "/api/v1/usuarios/primeiro-acesso/",
            {
                "pergunta_seguranca": "Qual sua cidade?",
                "resposta_seguranca": "Iracemápolis",
                "nova_senha": DEFAULT_PASSWORD,
                "confirmar_nova_senha": DEFAULT_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(r_same.status_code, 400)

        # Sem pergunta ou resposta
        r_no_q = self.client.post(
            "/api/v1/usuarios/primeiro-acesso/",
            {
                "pergunta_seguranca": "abc",
                "resposta_seguranca": "",
                "nova_senha": "NovaSenha2@",
                "confirmar_nova_senha": "NovaSenha2@",
            },
            format="json",
        )
        self.assertEqual(r_no_q.status_code, 400)

    def test_first_access_completes_hashes_answer_invalidates_old_token_and_unlocks_system(self):
        old_access = self._login_pending()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")

        r_ok = self.client.post(
            "/api/v1/usuarios/primeiro-acesso/",
            {
                "pergunta_seguranca": "Qual o nome do primeiro projeto?",
                "resposta_seguranca": "  SIGDEI Iracemápolis  ",
                "nova_senha": "NovaSenha2@",
                "confirmar_nova_senha": "NovaSenha2@",
            },
            format="json",
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertFalse(r_ok.data["user"]["primeiro_acesso"])
        new_access = r_ok.data["access"]

        self.pending_user.refresh_from_db()
        self.assertFalse(self.pending_user.primeiro_acesso)
        self.assertTrue(
            bcrypt.checkpw(b"sigdei iracem\xc3\xa1polis", self.pending_user.resposta_seguranca_hash.encode("utf-8"))
        )

        # Token antigo emitido antes do primeiro acesso é invalidado
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/v1/usuarios/").status_code, 401)

        # Novo token libera os módulos autorizados e impede repetir primeiro acesso
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
        self.assertEqual(self.client.get("/api/v1/usuarios/").status_code, 200)
        r_repeat = self.client.post(
            "/api/v1/usuarios/primeiro-acesso/",
            {
                "pergunta_seguranca": "Outra pergunta?",
                "resposta_seguranca": "Outra",
                "nova_senha": "OutraSenha3#",
                "confirmar_nova_senha": "OutraSenha3#",
            },
            format="json",
        )
        self.assertEqual(r_repeat.status_code, 400)
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(
                tipo_operacao="PRIMEIRO_ACESSO_CONCLUIDO",
                status="SUCESSO",
                usuario_afetado=self.pending_user,
            ).exists()
        )
