"""Testes matemáticos e de prevenção de dupla contagem para IC-01 a IC-04 e trilhas RF34."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class CrossIndicatorsMathTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.users = {
            CodigoSetor.SEBRAE: create_user(
                matricula="CR-SB",
                nome="SB",
                nivel_acesso=NivelAcesso.COLABORADOR,
                setor=self.setores[CodigoSetor.SEBRAE],
            ),
            CodigoSetor.BP: create_user(
                matricula="CR-BP",
                nome="BP",
                nivel_acesso=NivelAcesso.COLABORADOR,
                setor=self.setores[CodigoSetor.BP],
            ),
            CodigoSetor.PAT: create_user(
                matricula="CR-PAT",
                nome="PAT",
                nivel_acesso=NivelAcesso.COLABORADOR,
                setor=self.setores[CodigoSetor.PAT],
            ),
            CodigoSetor.PROCON: create_user(
                matricula="CR-PR",
                nome="PROCON",
                nivel_acesso=NivelAcesso.COLABORADOR,
                setor=self.setores[CodigoSetor.PROCON],
            ),
        }
        self.secretario = create_user(
            matricula="CR-SEC",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.client = APIClient()

    def _reg(self, setor_code, cnpj, razao, ramo, data_atend, campos):
        proc = AttendanceProcessorFactory.create_for_sector(setor_code)
        proc.process(
            AttendanceCommand(
                user=self.users[setor_code],
                setor=self.setores[setor_code],
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=data_atend,
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos=campos,
            )
        )

    def test_ic01_ic02_ic03_ic04_chronological_and_no_double_counting_and_procon_excluded(self):
        # Empresa 1 (Jornada completa): SEBRAE (10/01) -> 2 créditos BP liberados (100k em 15/02 + 100k em 20/02) -> PAT 12 vagas em 20/03
        # Múltiplos créditos NÃO podem multiplicar as 12 vagas no IC-02!
        self._reg(
            CodigoSetor.SEBRAE,
            "11222333000181",
            "Emp Jornada 1",
            RamoAtividade.VAREJO_GERAL,
            date(2026, 1, 10),
            {"SB01": "Orientação individual", "SB02": "Plano de negócio", "SB03": "MEI"},
        )
        self._reg(
            CodigoSetor.BP,
            "11222333000181",
            None,
            None,
            date(2026, 2, 15),
            {
                "BP01": "Liberada",
                "BP02": "100000.00",
                "BP03": "100000.00",
                "BP04": "Capital de giro",
                "BP05": 12,
                "BP06": "2026-02-01",
                "BP08": "2026-02-15",
                "BP10": 5,
                "BP12": "Sim",
            },
        )
        self._reg(
            CodigoSetor.BP,
            "11222333000181",
            None,
            None,
            date(2026, 2, 20),
            {
                "BP01": "Liberada",
                "BP02": "100000.00",
                "BP03": "100000.00",
                "BP04": "Investimento fixo",
                "BP05": 24,
                "BP06": "2026-02-10",
                "BP08": "2026-02-20",
                "BP10": 5,
                "BP12": "Sim",
            },
        )
        self._reg(
            CodigoSetor.PAT,
            "11222333000181",
            None,
            None,
            date(2026, 3, 20),
            {
                "PT01": "Captação de vaga",
                "PT02": 12,
                "PT03": "5211-10",
                "PT04": "1–2 SM",
                "PT05": "Médio",
                "PT06": False,
                "PT10": "2026-03-20",
            },
        )

        # Empresa 2 (Fora de ordem): PAT (05/01) -> SEBRAE (10/03), sem BP; + PROCON (não conta como multissetorial!)
        self._reg(
            CodigoSetor.PAT,
            "00000000000191",
            "Emp Ordem Inversa",
            RamoAtividade.INDUSTRIA_PRODUCAO,
            date(2026, 1, 5),
            {
                "PT01": "Captação de vaga",
                "PT02": 4,
                "PT03": "4110-10",
                "PT04": "Até 1 SM",
                "PT05": "Fundamental",
                "PT06": False,
                "PT10": "2026-01-05",
            },
        )
        self._reg(
            CodigoSetor.SEBRAE,
            "00000000000191",
            None,
            None,
            date(2026, 3, 10),
            {"SB01": "Consultoria", "SB02": "Tributário", "SB03": "ME/EPP"},
        )

        # Empresa 3: apenas 1 setor de fomento (PAT) + PROCON -> NÃO é multissetorial de fomento!
        self._reg(
            CodigoSetor.PAT,
            "12ABC34501DE35",
            "Emp PAT+PROCON",
            RamoAtividade.OUTROS,
            date(2026, 2, 1),
            {"PT01": "Orientação à empresa"},
        )
        self._reg(
            CodigoSetor.PROCON,
            "12ABC34501DE35",
            None,
            None,
            date(2026, 2, 5),
            {"PC01": "Reclamação (CIP)"},
        )

        qs = "data_inicio=2026-01-01&data_fim=2026-03-31"
        headers = auth_headers(self.secretario)

        # IC-01: 1 empresa (Emp 1) / 2 empresas SEBRAE (Emp 1 e Emp 2) = 50.00%
        ic01 = self.client.get(f"/api/v1/indicadores-cruzados/IC-01/?{qs}", **headers).data
        self.assertEqual(ic01["numerador"], 1)
        self.assertEqual(ic01["denominador"], 2)
        self.assertEqual(ic01["valor"], "50.00")

        # IC-02: 12 vagas (não 24!) / (200000 / 100000) = 6.00 vagas / R$ 100 mil
        ic02 = self.client.get(f"/api/v1/indicadores-cruzados/IC-02/?{qs}", **headers).data
        self.assertEqual(ic02["numerador"], 12)
        self.assertEqual(ic02["valor"], "6.00")

        # IC-03: apenas Emp 1 completou SEBRAE -> BP liberado -> PAT em ordem cronológica = 1
        ic03 = self.client.get(f"/api/v1/indicadores-cruzados/IC-03/?{qs}", **headers).data
        self.assertEqual(ic03["valor"], 1)

        # IC-04: Emp 1 (3 setores), Emp 2 (2 setores), Emp 3 (1 setor fomento + PROCON ignorado) -> 2/3 = 66.67%
        ic04 = self.client.get(f"/api/v1/indicadores-cruzados/IC-04/?{qs}", **headers).data
        self.assertEqual(ic04["numerador"], 2)
        self.assertEqual(ic04["denominador"], 3)
        self.assertEqual(ic04["valor"], "66.67")
        self.assertEqual(ic04["auxiliar"]["exatamente_1_setor"], 1)
        self.assertEqual(ic04["auxiliar"]["exatamente_2_setores"], 1)
        self.assertEqual(ic04["auxiliar"]["tres_setores"], 1)

        # Detalhamento de trilhas (RF34): não inclui PROCON nem campos específicos alheios
        trilhas = self.client.get(f"/api/v1/indicadores-cruzados/IC-04/detalhamento/?{qs}", **headers).data
        self.assertEqual(trilhas["total_empresas"], 2)
        for trilha in trilhas["trilhas"]:
            self.assertNotIn("PROCON", trilha["setores"])
            for ev in trilha["eventos"]:
                self.assertNotIn("valor_liberado", ev)
