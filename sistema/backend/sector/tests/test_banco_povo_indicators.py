"""Testes matemáticos independentes dos 9 indicadores do Banco do Povo (BP-I1 a BP-I9)."""

from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class BancoPovoIndicatorsMathTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_bp = create_user(
            matricula="IND-BP-1",
            nome="Col BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.secretario = create_user(
            matricula="IND-BP-SEC",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.client = APIClient()
        self.proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.BP)

    def _reg(self, cnpj, razao, ramo, data_atend, campos):
        self.proc.process(
            AttendanceCommand(
                user=self.col_bp,
                setor=self.setores[CodigoSetor.BP],
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=data_atend,
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos=campos,
            )
        )

    def test_bp_i1_to_bp_i9_exact_values_and_zero_denominator_handling(self):
        # Dataset controlado:
        # 2 operações liberadas (R$ 25.000,00 + R$ 15.000,00 = R$ 40.000,00; ticket = R$ 20.000,00)
        # 1 operação apenas Aprovada (não deve entrar em BP-I1!)
        # 1 operação Indeferida (motivo Restrição cadastral)
        self._reg(
            "11222333000181",
            "Emp A",
            RamoAtividade.VAREJO_GERAL,
            date(2026, 3, 10),
            {
                "BP01": "Liberada",
                "BP02": "30000.00",
                "BP03": "25000.00",
                "BP04": "Capital de giro",
                "BP05": 12,
                "BP06": "2026-03-01",
                "BP07": "2026-03-05",  # análise = 4 dias
                "BP08": "2026-03-10",  # protocolo->lib = 9 dias
                "BP10": 6,
                "BP12": "Sim",
            },
        )
        self._reg(
            "00000000000191",
            "Emp B",
            RamoAtividade.ALIMENTOS_BEBIDAS,
            date(2026, 3, 15),
            {
                "BP01": "Liberada",
                "BP02": "20000.00",
                "BP03": "15000.00",
                "BP04": "Investimento fixo",
                "BP05": 24,
                "BP06": "2026-03-05",
                "BP07": "2026-03-11",  # análise = 6 dias
                "BP08": "2026-03-16",  # protocolo->lib = 11 dias
                "BP10": 4,
                "BP12": "Não",
            },
        )
        self._reg(
            "12ABC34501DE35",
            "Emp C",
            RamoAtividade.VAREJO_GERAL,
            date(2026, 3, 18),
            {
                "BP01": "Aprovada",
                "BP02": "50000.00",
                "BP03": "40000.00",  # NÃO liberada!
                "BP04": "Misto",
                "BP06": "2026-03-10",
                "BP07": "2026-03-15",  # análise = 5 dias
                "BP10": 10,
                "BP12": "Não sabe",
            },
        )
        self._reg(
            "12ABC34501DE35",
            None,
            None,
            date(2026, 3, 20),
            {
                "BP01": "Indeferida",
                "BP02": "10000.00",
                "BP04": "Capital de giro",
                "BP06": "2026-03-12",
                "BP07": "2026-03-17",  # análise = 5 dias
                "BP09": "Restrição cadastral",
                "BP10": 2,
                "BP12": "Não",
            },
        )

        qs = "data_inicio=2026-03-01&data_fim=2026-03-31"
        headers = auth_headers(self.secretario)

        # BP-I1: 40000.00 (sem os 40000 apenas aprovados)
        r1 = self.client.get(f"/api/v1/indicadores/BP-I1/?{qs}", **headers)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.data["valor"], "40000.00")
        self.assertEqual(r1.data["grafico"], "bar")

        # BP-I2: 40000 / 2 = 20000.00
        r2 = self.client.get(f"/api/v1/indicadores/BP-I2/?{qs}", **headers)
        self.assertEqual(r2.data["valor"], "20000.00")

        # BP-I3: 2 liberadas / 4 protocoladas = 50.00% (PROVISORIO)
        r3 = self.client.get(f"/api/v1/indicadores/BP-I3/?{qs}", **headers)
        self.assertEqual(r3.data["status"], "PROVISORIO")
        self.assertEqual(r3.data["valor"], "50.00")

        # BP-I4: (4 + 6 + 5 + 5) / 4 = 5.00 dias
        r4 = self.client.get(f"/api/v1/indicadores/BP-I4/?{qs}", **headers)
        self.assertEqual(r4.data["valor"], "5.00")
        self.assertEqual(r4.data["grafico"], "line")

        # BP-I5: (9 + 11) / 2 = 10.00 dias
        r5 = self.client.get(f"/api/v1/indicadores/BP-I5/?{qs}", **headers)
        self.assertEqual(r5.data["valor"], "10.00")

        # BP-I6: 100% Restrição cadastral
        r6 = self.client.get(f"/api/v1/indicadores/BP-I6/?{qs}", **headers)
        self.assertEqual(r6.data["grupos"][0]["categoria"], "Restrição cadastral")
        self.assertEqual(r6.data["grupos"][0]["valor"], "100.00")

        # BP-I7: 2/4 Capital de giro (50.00%), 1/4 Investimento fixo (25.00%), 1/4 Misto (25.00%)
        r7 = self.client.get(f"/api/v1/indicadores/BP-I7/?{qs}", **headers)
        by_cat = {g["categoria"]: g["valor"] for g in r7.data["grupos"]}
        self.assertEqual(by_cat["Capital de giro"], "50.00")
        self.assertEqual(by_cat["Investimento fixo"], "25.00")
        self.assertEqual(by_cat["Misto"], "25.00")

        # BP-I8: (6 + 4) / (40000 / 100000) = 10 / 0.4 = 25.00
        r8 = self.client.get(f"/api/v1/indicadores/BP-I8/?{qs}", **headers)
        self.assertEqual(r8.data["valor"], "25.00")

        # BP-I9: Varejo 25000.00, Alimentos 15000.00
        r9 = self.client.get(f"/api/v1/indicadores/BP-I9/?{qs}", **headers)
        ramos = {g["categoria"]: g["valor"] for g in r9.data["grupos"]}
        self.assertEqual(ramos[RamoAtividade.VAREJO_GERAL], "25000.00")
        self.assertEqual(ramos[RamoAtividade.ALIMENTOS_BEBIDAS], "15000.00")

        # Período vazio -> NAO_CALCULAVEL para divisões por zero
        r_empty = self.client.get("/api/v1/indicadores/BP-I2/?data_inicio=2025-01-01&data_fim=2025-01-31", **headers)
        self.assertEqual(r_empty.data["status"], "NAO_CALCULAVEL")
