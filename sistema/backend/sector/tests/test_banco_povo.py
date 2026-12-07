"""Testes operacionais completos do setor Banco do Povo (BP01 a BP12)."""

from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class BancoPovoAttendanceTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_bp = create_user(
            matricula="BP-USR-1",
            nome="Atendente Banco do Povo",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.client = APIClient()

    def _post(self, campos, data_atend=None):
        return self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Comércio BP Ltda",
                    "ramo_atividade": RamoAtividade.VAREJO_GERAL,
                },
                "data_atendimento": (data_atend or date.today()).isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": campos,
            },
            format="json",
            **auth_headers(self.col_bp),
        )

    def test_liberada_full_valid_and_monetary_and_date_constraints(self):
        hoje = date.today()
        r_ok = self._post(
            {
                "BP01": "Liberada",
                "BP02": "10.000,50",
                "BP03": "8.500,25",
                "BP04": "Misto",
                "BP05": 18,
                "BP06": (hoje - timedelta(days=10)).isoformat(),
                "BP07": (hoje - timedelta(days=5)).isoformat(),
                "BP08": hoje.isoformat(),
                "BP10": 4,
                "BP11": 2,
                "BP12": "Não sabe",
            }
        )
        self.assertEqual(r_ok.status_code, 201)
        self.assertEqual(r_ok.data["atendimento"]["campos_especificos"]["BP03"], "8500.25")
        self.assertEqual(r_ok.data["atendimento"]["campos_especificos"]["BP12"], "Não sabe")

        # Valor aprovado > solicitado -> 400
        r_gt = self._post(
            {
                "BP01": "Liberada",
                "BP02": "5000.00",
                "BP03": "6000.00",
                "BP04": "Capital de giro",
                "BP05": 12,
                "BP06": (hoje - timedelta(days=5)).isoformat(),
                "BP08": hoje.isoformat(),
                "BP10": 1,
                "BP12": "Sim",
            }
        )
        self.assertEqual(r_gt.status_code, 400)
        self.assertIn("BP03", r_gt.data["campos"])

        # Data liberação anterior à decisão -> 400
        r_date = self._post(
            {
                "BP01": "Liberada",
                "BP02": "5000.00",
                "BP03": "4000.00",
                "BP04": "Capital de giro",
                "BP05": 12,
                "BP06": (hoje - timedelta(days=10)).isoformat(),
                "BP07": (hoje - timedelta(days=2)).isoformat(),
                "BP08": (hoje - timedelta(days=5)).isoformat(),
                "BP10": 1,
                "BP12": "Não",
            }
        )
        self.assertEqual(r_date.status_code, 400)
        self.assertIn("BP08", r_date.data["campos"])

    def test_indeferida_requires_motivo_and_decisao(self):
        hoje = date.today()
        r_missing = self._post(
            {
                "BP01": "Indeferida",
                "BP02": "5000.00",
                "BP04": "Investimento fixo",
                "BP06": (hoje - timedelta(days=3)).isoformat(),
                "BP10": 2,
                "BP12": "Não",
            }
        )
        self.assertEqual(r_missing.status_code, 400)
        self.assertIn("BP07", r_missing.data["campos"])
        self.assertIn("BP09", r_missing.data["campos"])
