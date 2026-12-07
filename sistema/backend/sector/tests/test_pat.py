"""Testes operacionais completos do setor PAT (PT01 a PT11)."""

from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class PATAttendanceTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_pat = create_user(
            matricula="PAT-USR-1",
            nome="Atendente PAT",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PAT],
        )
        self.client = APIClient()

    def _post(self, campos, desfecho=DesfechoAtendimento.RESOLVIDO):
        return self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Indústria PAT Ltda",
                    "ramo_atividade": RamoAtividade.INDUSTRIA_PRODUCAO,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": desfecho,
                "campos_especificos": campos,
            },
            format="json",
            **auth_headers(self.col_pat),
        )

    def test_captacao_encaminhamento_and_orientacao_rules(self):
        hoje = date.today()
        r_cap = self._post(
            {
                "PT01": "Captação de vaga",
                "PT02": 3,
                "PT03": "5211-10",
                "PT04": "1–2 SM",
                "PT05": "Médio",
                "PT06": False,
                "PT10": hoje.isoformat(),
            }
        )
        self.assertEqual(r_cap.status_code, 201)
        self.assertEqual(r_cap.data["atendimento"]["campos_especificos"]["PT06"], False)

        # Encaminhamento Não contratado exige PT09
        r_nc = self._post(
            {
                "PT01": "Encaminhamento a vaga",
                "PT03": "5211-10",
                "PT07": 2,
                "PT08": "Não contratado",
            }
        )
        self.assertEqual(r_nc.status_code, 400)
        self.assertIn("PT09", r_nc.data["campos"])

        # Encaminhamento Contratado exige PT11 não futura
        r_cont = self._post(
            {
                "PT01": "Encaminhamento a vaga",
                "PT03": "5211-10",
                "PT07": 1,
                "PT08": "Contratado",
                "PT11": (hoje + timedelta(days=1)).isoformat(),
            }
        )
        self.assertEqual(r_cont.status_code, 400)
        self.assertIn("PT11", r_cont.data["campos"])

        # Orientação à empresa não aceita PT02
        r_ori = self._post(
            {
                "PT01": "Orientação à empresa",
                "PT02": 2,
            }
        )
        self.assertEqual(r_ori.status_code, 400)
        self.assertIn("PT02", r_ori.data["campos"])
