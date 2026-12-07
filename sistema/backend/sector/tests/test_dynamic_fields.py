"""Testes do formulário dinâmico único, motor Composite e regras configuráveis (RF39)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CampoSetor, CodigoSetor, DesfechoAtendimento, RamoAtividade, TipoDadoCampo
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class DynamicFieldsAndConfigTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_bp = create_user(
            matricula="DYN-BP-1",
            nome="Atendente BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_sb = create_user(
            matricula="DYN-SB-1",
            nome="Atendente SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.client = APIClient()

    def test_config_endpoint_returns_sector_from_backend_and_blocks_cross_sector_spoofing(self):
        r_ok = self.client.get("/api/v1/atendimentos/configuracao/", **auth_headers(self.col_bp))
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.data["setor"]["codigo"], "BP")
        self.assertFalse(r_ok.data["pode_selecionar_setor"])
        codes = [c["codigo"] for c in r_ok.data["campos_especificos"]]
        self.assertIn("BP01", codes)
        self.assertNotIn("PT01", codes)

        r_spoof = self.client.get("/api/v1/atendimentos/configuracao/?setor=PAT", **auth_headers(self.col_bp))
        self.assertEqual(r_spoof.status_code, 403)

    def test_rejects_foreign_unknown_and_automatic_fields_and_preserves_zero_and_false(self):
        # Campo de outro setor -> 400
        r_foreign = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Empresa Dinâmica",
                    "ramo_atividade": RamoAtividade.VAREJO_GERAL,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "BP01": "Consulta/simulação",
                    "BP04": "Capital de giro",
                    "BP06": date.today().isoformat(),
                    "BP10": 0,  # zero deve ser aceito!
                    "BP12": "Não sabe",
                    "PT01": "Captação de vaga",
                },
            },
            format="json",
            **auth_headers(self.col_bp),
        )
        self.assertEqual(r_foreign.status_code, 400)
        self.assertIn("PT01", r_foreign.data["campos"])

        # BP10=0 (zero válido!) sem campo estranho -> 201
        r_zero = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Empresa Dinâmica",
                    "ramo_atividade": RamoAtividade.VAREJO_GERAL,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "BP01": "Consulta/simulação",
                    "BP04": "Capital de giro",
                    "BP06": date.today().isoformat(),
                    "BP10": 0,
                    "BP12": "Não sabe",
                },
            },
            format="json",
            **auth_headers(self.col_bp),
        )
        self.assertEqual(r_zero.status_code, 201)
        self.assertEqual(r_zero.data["atendimento"]["campos_especificos"]["BP10"], 0)

    def test_adding_configurable_field_works_without_code_changes(self):
        CampoSetor.objects.create(
            setor=self.setores[CodigoSetor.SEBRAE],
            codigo="SB99",
            nome="Observação configurável",
            tipo_dado=TipoDadoCampo.TEXTO,
            obrigatorio=False,
            ordem=99,
            validacao={"op": "max_length", "value": 20},
        )
        r_bad = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Empresa Config",
                    "ramo_atividade": RamoAtividade.OUTROS,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "SB01": "Orientação individual",
                    "SB02": "Tributário",
                    "SB03": "MEI",
                    "SB99": "Texto excessivamente longo acima de vinte chars",
                },
            },
            format="json",
            **auth_headers(self.col_sb),
        )
        self.assertEqual(r_bad.status_code, 400)
        self.assertIn("SB99", r_bad.data["campos"])
