"""Testes do escopo reduzido e sigilo estrito do PROCON (RF37, RN22, RNF17)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class ProconScopeAndSecrecyTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_procon = create_user(
            matricula="PR-COL-1",
            nome="Atendente PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )
        self.ges_pat = create_user(
            matricula="PAT-GES-1",
            nome="Gestor PAT",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=self.setores[CodigoSetor.PAT],
        )
        self.secretario = create_user(
            matricula="PR-SEC-1",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.client = APIClient()

    def test_procon_registration_and_isolation_from_other_sectors(self):
        r_ok = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "12ABC34501DE35",
                    "razao_social": "Fornecedor Sigiloso Ltda",
                    "ramo_atividade": RamoAtividade.VAREJO_GERAL,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.PENDENTE,
                "campos_especificos": {"PC01": "Audiência de conciliação"},
            },
            format="json",
            **auth_headers(self.col_procon),
        )
        self.assertEqual(r_ok.status_code, 201)
        atend_id = r_ok.data["atendimento"]["id"]
        emp_id = r_ok.data["atendimento"]["empresa"]["id"]

        # Gestor do PAT não pode listar, detalhar nem ver empresa/histórico do PROCON
        self.assertEqual(
            self.client.get("/api/v1/atendimentos/", **auth_headers(self.ges_pat)).data["count"],
            0,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/atendimentos/{atend_id}/", **auth_headers(self.ges_pat)).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/empresas/{emp_id}/historico/", **auth_headers(self.ges_pat)).data["count"],
            0,
        )
        self.assertEqual(
            self.client.get("/api/v1/empresas/", **auth_headers(self.ges_pat)).data["count"],
            0,
        )

        # Secretário e usuário do PROCON acessam normalmente
        self.assertEqual(
            self.client.get(f"/api/v1/atendimentos/{atend_id}/", **auth_headers(self.secretario)).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/atendimentos/{atend_id}/", **auth_headers(self.col_procon)).status_code,
            200,
        )
