"""Testes matemáticos independentes dos 8 indicadores do SEBRAE Aqui (SB-I1 a SB-I8)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class SebraeIndicatorsMathTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_sb = create_user(
            matricula="IND-SB-1",
            nome="Col SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.client = APIClient()
        self.proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.SEBRAE)

    def _reg(self, cnpj, razao, ramo, data_atend, campos):
        self.proc.process(
            AttendanceCommand(
                user=self.col_sb,
                setor=self.setores[CodigoSetor.SEBRAE],
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=data_atend,
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos=campos,
            )
        )

    def test_sb_i1_to_sb_i8_calculations_including_zero_rating_and_null_handling(self):
        # Atendimento 1 (Emp A): tema Formalização, nota 0.00 (zero válido!)
        self._reg(
            "11222333000181",
            "Emp SB A",
            RamoAtividade.SERVICOS_PROFISSIONAIS,
            date(2026, 5, 1),
            {
                "SB01": "Orientação individual",
                "SB02": "Formalização",
                "SB03": "Informal",
                "SB07": "0.00",
            },
        )
        # Atendimento 2 (Emp A — retorno! SB09=1): Formalização de MEI concluída = True, sem nota (NULL)
        self._reg(
            "11222333000181",
            None,
            None,
            date(2026, 5, 10),
            {
                "SB01": "Formalização de MEI",
                "SB02": "Formalização",
                "SB03": "MEI",
                "SB04": True,
            },
        )
        # Atendimento 3 (Emp B): Formalização de MEI NÃO concluída = False, nota 10.00
        self._reg(
            "00000000000191",
            "Emp SB B",
            RamoAtividade.VAREJO_GERAL,
            date(2026, 5, 12),
            {
                "SB01": "Formalização de MEI",
                "SB02": "Tributário",
                "SB03": "Informal",
                "SB04": False,
                "SB07": "10.00",
            },
        )
        # Atendimento 4 (Emp B — retorno!): Curso/oficina, 20 participantes, 180 min (3.00 horas)
        self._reg(
            "00000000000191",
            None,
            None,
            date(2026, 5, 20),
            {
                "SB01": "Curso/oficina",
                "SB02": "Finanças/fluxo de caixa",
                "SB03": "ME/EPP",
                "SB05": 20,
                "SB06": 180,
            },
        )

        qs = "data_inicio=2026-05-01&data_fim=2026-05-31"
        headers = auth_headers(self.col_sb)

        self.assertEqual(self.client.get(f"/api/v1/indicadores/SB-I1/?{qs}", **headers).data["valor"], 4)
        self.assertEqual(self.client.get(f"/api/v1/indicadores/SB-I2/?{qs}", **headers).data["valor"], 1)
        # SB-I3: 1 formalizado / 2 tema Formalização = 50.00%
        self.assertEqual(self.client.get(f"/api/v1/indicadores/SB-I3/?{qs}", **headers).data["valor"], "50.00")
        # SB-I4: 180 min (3.00 horas em auxiliar)
        r4 = self.client.get(f"/api/v1/indicadores/SB-I4/?{qs}", **headers)
        self.assertEqual(r4.data["valor"], 180)
        self.assertEqual(r4.data["auxiliar"]["horas"], "3.00")
        # SB-I5: 20 participantes
        self.assertEqual(self.client.get(f"/api/v1/indicadores/SB-I5/?{qs}", **headers).data["valor"], 20)
        # SB-I6: Formalização 50.00%, Tributário 25.00%, Finanças 25.00%
        r6 = self.client.get(f"/api/v1/indicadores/SB-I6/?{qs}", **headers)
        temas = {g["categoria"]: g["valor"] for g in r6.data["grupos"]}
        self.assertEqual(temas["Formalização"], "50.00")
        # SB-I7: média de (0.00 + 10.00) / 2 = 5.00 (NULL ignorado, 0 incluído)
        r7 = self.client.get(f"/api/v1/indicadores/SB-I7/?{qs}", **headers)
        self.assertEqual(r7.data["valor"], "5.00")
        self.assertEqual(r7.data["denominador"], 2)
        # SB-I8: 2 empresas distintas, ambas tiveram retorno (Emp A e Emp B) = 100.00%
        self.assertEqual(self.client.get(f"/api/v1/indicadores/SB-I8/?{qs}", **headers).data["valor"], "100.00")
