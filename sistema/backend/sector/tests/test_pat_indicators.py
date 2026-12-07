"""Testes matemáticos independentes dos 9 indicadores do PAT (PT-I1 a PT-I9)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class PATIndicatorsMathTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_pat = create_user(
            matricula="IND-PAT-1",
            nome="Col PAT",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PAT],
        )
        self.client = APIClient()
        self.proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.PAT)

    def _reg(self, cnpj, razao, ramo, data_atend, campos):
        self.proc.process(
            AttendanceCommand(
                user=self.col_pat,
                setor=self.setores[CodigoSetor.PAT],
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=data_atend,
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos=campos,
            )
        )

    def test_pt_i1_to_pt_i9_calculations_and_pt_i5_limitation(self):
        # 2 captações na mesma empresa (3 + 2 = 5 vagas, 1 empresa parceira distinta)
        self._reg(
            "11222333000181",
            "Emp PAT 1",
            RamoAtividade.VAREJO_GERAL,
            date(2026, 4, 2),
            {
                "PT01": "Captação de vaga",
                "PT02": 3,
                "PT03": "5211-10",
                "PT04": "1–2 SM",
                "PT05": "Médio",
                "PT06": False,
                "PT10": "2026-04-02",
            },
        )
        self._reg(
            "11222333000181",
            None,
            None,
            date(2026, 4, 5),
            {
                "PT01": "Captação de vaga",
                "PT02": 2,
                "PT03": "4110-10",
                "PT04": "2–3 SM",
                "PT05": "Superior",
                "PT06": True,
                "PT10": "2026-04-05",
            },
        )
        # 1 orientação (não deve entrar em PT-I8 empresas parceiras de captação)
        self._reg(
            "00000000000191",
            "Emp Orientada",
            RamoAtividade.OUTROS,
            date(2026, 4, 6),
            {"PT01": "Orientação à empresa"},
        )
        # 2 encaminhamentos: 1 Contratado (4 encaminhamentos), 1 Não contratado (6 encaminhamentos)
        self._reg(
            "11222333000181",
            None,
            None,
            date(2026, 4, 10),
            {
                "PT01": "Encaminhamento a vaga",
                "PT03": "5211-10",
                "PT07": 4,
                "PT08": "Contratado",
                "PT11": "2026-04-10",
            },
        )
        self._reg(
            "11222333000181",
            None,
            None,
            date(2026, 4, 12),
            {
                "PT01": "Encaminhamento a vaga",
                "PT03": "5211-10",
                "PT07": 6,
                "PT08": "Não contratado",
                "PT09": "Perfil não aderente",
            },
        )

        qs = "data_inicio=2026-04-01&data_fim=2026-04-30"
        headers = auth_headers(self.col_pat)

        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I1/?{qs}", **headers).data["valor"], 5)
        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I2/?{qs}", **headers).data["valor"], 1)
        # PT-I3: 1 contratado / 10 encaminhamentos = 10.00%
        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I3/?{qs}", **headers).data["valor"], "10.00")
        # PT-I4: 1 contratado / 5 vagas captadas = 20.00%
        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I4/?{qs}", **headers).data["valor"], "20.00")
        # PT-I5: sem PT10+PT11 no mesmo registro -> NAO_CALCULAVEL (sem inventar vínculo!)
        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I5/?{qs}", **headers).data["status"], "NAO_CALCULAVEL")
        # PT-I6: ranking CBO (3 + 2 = 5)
        r6 = self.client.get(f"/api/v1/indicadores/PT-I6/?{qs}", **headers)
        self.assertEqual(r6.data["valor"], 5)
        self.assertEqual(r6.data["grupos"][0]["valor"], 3)
        # PT-I7: 100% Perfil não aderente
        r7 = self.client.get(f"/api/v1/indicadores/PT-I7/?{qs}", **headers)
        self.assertEqual(r7.data["grupos"][0]["categoria"], "Perfil não aderente")
        self.assertEqual(r7.data["grupos"][0]["valor"], "100.00")
        # PT-I8: 1 empresa parceira distinta (orientação excluída)
        self.assertEqual(self.client.get(f"/api/v1/indicadores/PT-I8/?{qs}", **headers).data["valor"], 1)
        # PT-I9: 50% 1-2 SM, 50% 2-3 SM
        r9 = self.client.get(f"/api/v1/indicadores/PT-I9/?{qs}", **headers)
        faixas = {g["categoria"]: g["valor"] for g in r9.data["grupos"]}
        self.assertEqual(faixas["1–2 SM"], "50.00")
        self.assertEqual(faixas["2–3 SM"], "50.00")
