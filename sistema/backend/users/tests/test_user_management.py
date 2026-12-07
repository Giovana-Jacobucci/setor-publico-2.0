"""Testes de gerenciamento de usuários: cadastro, consulta, busca, filtro, paginação e US06 (Seção 42)."""

from datetime import date
import json

from django.test import TestCase
from rest_framework.test import APIClient

from sector.cnpj import cnpj_check_digits
from sector.models import Atendimento, DesfechoAtendimento, Empresa, RamoAtividade
from users.models import AuditoriaSeguranca, NivelAcesso, Users

from .helpers import DEFAULT_PASSWORD, create_all_role_matrix_users, create_user, ensure_official_sectors


class UserManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.users = create_all_role_matrix_users()

    def _auth_as(self, user: Users):
        self.client.force_authenticate(user=user)

    def test_secretario_creates_user_and_rejects_privileged_payload_injection(self):
        self._auth_as(self.users["secretario"])
        resp = self.client.post(
            "/api/v1/usuarios/",
            {
                "matricula": "00777",
                "nome": "Novo Colaborador PAT",
                "funcao": "Atendente",
                "id_setor": self.sectors["PAT"].id_setor,
                "nivel_acesso": NivelAcesso.COLABORADOR,
                "senha": DEFAULT_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(resp.data["primeiro_acesso"])
        self.assertEqual(resp.data["matricula"], "00777")
        self.assertNotIn("senha_hash", json.dumps(resp.data))

        # Tentativa de injetar atributos proibidos/legados no payload
        resp_inj = self.client.post(
            "/api/v1/usuarios/",
            {
                "matricula": "00778",
                "nome": "Injetado",
                "funcao": "Teste",
                "id_setor": self.sectors["PAT"].id_setor,
                "nivel_acesso": NivelAcesso.COLABORADOR,
                "senha": DEFAULT_PASSWORD,
                "is_superuser": True,
                "visao_estrategica": True,
            },
            format="json",
        )
        self.assertEqual(resp_inj.status_code, 400)

        # Perfil legado Administrador é recusado
        resp_adm = self.client.post(
            "/api/v1/usuarios/",
            {
                "matricula": "00779",
                "nome": "Admin Legado",
                "funcao": "Admin",
                "nivel_acesso": "Administrador",
                "senha": DEFAULT_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(resp_adm.status_code, 400)

    def test_gestor_and_colaborador_cannot_create_or_delete_users(self):
        for role_key in ("gestor_bp", "colab_bp"):
            self._auth_as(self.users[role_key])
            r_post = self.client.post(
                "/api/v1/usuarios/",
                {
                    "matricula": f"BLK-{role_key}",
                    "nome": "Bloqueado",
                    "funcao": "Teste",
                    "id_setor": self.sectors["BP"].id_setor,
                    "nivel_acesso": NivelAcesso.COLABORADOR,
                    "senha": DEFAULT_PASSWORD,
                },
                format="json",
            )
            self.assertEqual(r_post.status_code, 403)
            r_del = self.client.delete(f"/api/v1/usuarios/{self.users['colab_pat'].id_usuario}/")
            self.assertIn(r_del.status_code, (403, 404))

    def test_query_search_filter_and_pagination_by_profile(self):
        # Secretário vê todos, filtra por setor e pesquisa preservando zeros à esquerda
        create_user(
            matricula="00042",
            nome="Maria Zeros",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["BP"],
        )
        self._auth_as(self.users["secretario"])
        r_all = self.client.get("/api/v1/usuarios/")
        self.assertEqual(r_all.status_code, 200)
        self.assertIn("results", r_all.data)
        self.assertEqual(r_all.data["count"], 10)

        r_search = self.client.get("/api/v1/usuarios/?search=00042")
        self.assertEqual(r_search.data["count"], 1)
        self.assertEqual(r_search.data["results"][0]["matricula"], "00042")

        r_filter = self.client.get("/api/v1/usuarios/?setor=PAT")
        self.assertEqual(r_filter.data["count"], 2)

        # Gestor BP vê apenas usuários do BP mesmo se tentar forçar ?setor=PAT
        self._auth_as(self.users["gestor_bp"])
        r_gestor = self.client.get("/api/v1/usuarios/?setor=PAT")
        self.assertEqual(r_gestor.status_code, 200)
        self.assertTrue(all(u["codigo_setor"] == "BP" for u in r_gestor.data["results"]))

        # Colaborador não acessa listagem gerencial
        self._auth_as(self.users["colab_bp"])
        self.assertEqual(self.client.get("/api/v1/usuarios/").status_code, 403)

    def test_delete_or_deactivate_preserves_attendance_authorship_and_blocks_login(self):
        self._auth_as(self.users["secretario"])

        # Usuário sem atendimentos -> exclusão física (204)
        temp = create_user(
            matricula="TMP-DEL",
            nome="Temporário",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.sectors["SEBRAE"],
        )
        r_phys = self.client.delete(f"/api/v1/usuarios/{temp.id_usuario}/")
        self.assertEqual(r_phys.status_code, 204)
        self.assertFalse(Users.objects.filter(pk=temp.pk).exists())

        # Usuário com atendimento -> desativação lógica (200) preservando autoria
        colab_bp = self.users["colab_bp"]
        base = "112223330001"
        emp = Empresa.objects.create(
            cnpj=base + cnpj_check_digits(base),
            razao_social="Empresa Teste US06",
            ramo_atividade=RamoAtividade.COMERCIO_VAREJO if hasattr(RamoAtividade, "COMERCIO_VAREJO") else RamoAtividade.VAREJO_GERAL,
        )
        atend = Atendimento.objects.create(
            empresa=emp,
            setor=self.sectors["BP"],
            colaborador=colab_bp,
            data_atendimento=date(2026, 10, 10),
            desfecho=DesfechoAtendimento.RESOLVIDO,
        )

        # Emite token antes da desativação
        self.client.force_authenticate(user=None)
        login_colab = self.client.post(
            "/api/v1/login/",
            {"matricula": colab_bp.matricula, "senha": DEFAULT_PASSWORD},
            format="json",
        )
        colab_token = login_colab.data["access"]

        self._auth_as(self.users["secretario"])
        r_deact = self.client.delete(f"/api/v1/usuarios/{colab_bp.id_usuario}/")
        self.assertEqual(r_deact.status_code, 200)
        self.assertEqual(r_deact.data["acao"], "desativado")

        colab_bp.refresh_from_db()
        self.assertFalse(colab_bp.ativo)
        atend.refresh_from_db()
        self.assertEqual(atend.colaborador_id, colab_bp.id_usuario)

        # Usuário desativado perde acesso imediato com token antigo e não consegue novo login
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {colab_token}")
        self.assertEqual(self.client.get("/api/v1/usuarios/me/").status_code, 401)
        self.client.credentials()
        self.assertEqual(
            self.client.post(
                "/api/v1/login/",
                {"matricula": colab_bp.matricula, "senha": DEFAULT_PASSWORD},
                format="json",
            ).status_code,
            401,
        )

    def test_cannot_delete_self_or_last_active_secretario(self):
        sec = self.users["secretario"]
        self._auth_as(sec)
        self.assertEqual(self.client.delete(f"/api/v1/usuarios/{sec.id_usuario}/").status_code, 400)

        sec2 = create_user(
            matricula="SEC-002",
            nome="Segundo Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self._auth_as(sec2)
        self.assertEqual(self.client.delete(f"/api/v1/usuarios/{sec.id_usuario}/").status_code, 204)
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="EXCLUSAO_USUARIO", status="SUCESSO").exists()
        )
