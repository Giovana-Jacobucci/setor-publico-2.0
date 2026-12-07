"""Testes de Views PostgreSQL reais, evolução temporal, comparação, configuração e permissões."""

from __future__ import annotations

from datetime import date

from django.db import connection
from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class IndicatorServicesAndPermissionsTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.secretario = create_user(
            matricula="SRV-SEC",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.ges_bp = create_user(
            matricula="SRV-GES-BP",
            nome="Gestor BP",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_bp = create_user(
            matricula="SRV-COL-BP",
            nome="Col BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.client = APIClient()

    def test_postgresql_views_exist_in_information_schema(self):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_name
                FROM information_schema.views
                WHERE table_schema = 'public'
                  AND table_name LIKE 'vw_ind_%'
                """
            )
            views = {row[0] for row in cursor.fetchall()}
        self.assertTrue(
            {"vw_ind_bp_base", "vw_ind_pat_base", "vw_ind_sebrae_base", "vw_ind_fomento_eventos"} <= views
        )

    def test_evolution_recomputes_weighted_annual_and_comparison_handles_zero_and_pp(self):
        proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.BP)
        # Janeiro: 1 operação de R$ 10.000,00 (ticket Jan = 10.000)
        proc.process(
            AttendanceCommand(
                user=self.col_bp,
                setor=self.setores[CodigoSetor.BP],
                cnpj="11222333000181",
                razao_social="Emp Evolução",
                ramo_atividade=RamoAtividade.VAREJO_GERAL,
                data_atendimento=date(2026, 1, 10),
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos={
                    "BP01": "Liberada",
                    "BP02": "10000.00",
                    "BP03": "10000.00",
                    "BP04": "Capital de giro",
                    "BP05": 12,
                    "BP06": "2026-01-05",
                    "BP08": "2026-01-10",
                    "BP10": 2,
                    "BP12": "Não",
                },
            )
        )
        # Fevereiro: 3 operações de R$ 30.000,00 cada (ticket Fev = 30.000)
        # Média simples de médias mensais seria (10k + 30k)/2 = 20k, mas o real é 100k / 4 = 25.000,00!
        for dia in (5, 10, 15):
            proc.process(
                AttendanceCommand(
                    user=self.col_bp,
                    setor=self.setores[CodigoSetor.BP],
                    cnpj="11222333000181",
                    razao_social=None,
                    ramo_atividade=None,
                    data_atendimento=date(2026, 2, dia),
                    desfecho=DesfechoAtendimento.RESOLVIDO,
                    campos_especificos={
                        "BP01": "Liberada",
                        "BP02": "30000.00",
                        "BP03": "30000.00",
                        "BP04": "Capital de giro",
                        "BP05": 12,
                        "BP06": "2026-02-01",
                        "BP08": f"2026-02-{dia:02d}",
                        "BP10": 2,
                        "BP12": "Não",
                    },
                )
            )

        r_evo = self.client.get(
            "/api/v1/indicadores/BP-I2/evolucao/?data_inicio=2026-01-01&data_fim=2026-02-28&granularidade=mensal",
            **auth_headers(self.ges_bp),
        )
        self.assertEqual(r_evo.status_code, 200)
        self.assertEqual(r_evo.data["consolidado"]["valor"], "25000.00")
        self.assertEqual([p["valor"] for p in r_evo.data["serie"]], ["10000.00", "30000.00"])

        # Comparação Jan vs Fev para BP-I1: 10000 -> 90000 (diff +80000.00, +800.00%)
        r_cmp = self.client.get(
            "/api/v1/indicadores/BP-I1/comparar-periodos/"
            "?inicio_a=2026-01-01&fim_a=2026-01-31&inicio_b=2026-02-01&fim_b=2026-02-28",
            **auth_headers(self.ges_bp),
        )
        self.assertEqual(r_cmp.status_code, 200)
        self.assertEqual(r_cmp.data["diferenca_absoluta"], "80000.00")
        self.assertEqual(r_cmp.data["variacao_relativa_percentual"], "800.00")

        # Período A zerado -> variação relativa None sem erro
        r_cmp_zero = self.client.get(
            "/api/v1/indicadores/BP-I1/comparar-periodos/"
            "?inicio_a=2025-12-01&fim_a=2025-12-31&inicio_b=2026-01-01&fim_b=2026-01-31",
            **auth_headers(self.ges_bp),
        )
        self.assertEqual(r_cmp_zero.status_code, 200)
        self.assertIsNone(r_cmp_zero.data["variacao_relativa_percentual"])

    def test_permissions_and_configuration_rf11_rf12(self):
        # Colaborador não acessa cruzados nem configura painel
        self.assertEqual(self.client.get("/api/v1/indicadores-cruzados/", **auth_headers(self.col_bp)).status_code, 403)
        self.assertEqual(
            self.client.put(
                "/api/v1/indicadores/configuracao/",
                {"indicadores": [{"codigo": "BP-I1", "exibir": False, "ordem": 1}]},
                format="json",
                **auth_headers(self.col_bp),
            ).status_code,
            403,
        )

        # Gestor BP não acessa indicador do PAT nem configura PAT
        self.assertEqual(self.client.get("/api/v1/indicadores/PT-I1/", **auth_headers(self.ges_bp)).status_code, 403)
        self.assertEqual(
            self.client.put(
                "/api/v1/indicadores/configuracao/?setor=PAT",
                {"indicadores": [{"codigo": "PT-I1", "exibir": False, "ordem": 1}]},
                format="json",
                **auth_headers(self.ges_bp),
            ).status_code,
            403,
        )

        # Gestor BP configura o próprio setor e Secretário configura PAT
        r_cfg_ges = self.client.put(
            "/api/v1/indicadores/configuracao/",
            {"indicadores": [{"codigo": "BP-I1", "exibir": False, "ordem": 1}]},
            format="json",
            **auth_headers(self.ges_bp),
        )
        self.assertEqual(r_cfg_ges.status_code, 200)
        r_cfg_sec = self.client.put(
            "/api/v1/indicadores/configuracao/?setor=PAT",
            {"indicadores": [{"codigo": "PT-I1", "exibir": True, "ordem": 1}]},
            format="json",
            **auth_headers(self.secretario),
        )
        self.assertEqual(r_cfg_sec.status_code, 200)
        # Rejeita indicador de outro setor
        r_bad_ind = self.client.put(
            "/api/v1/indicadores/configuracao/?setor=BP",
            {"indicadores": [{"codigo": "PT-I1", "exibir": True, "ordem": 1}]},
            format="json",
            **auth_headers(self.secretario),
        )
        self.assertEqual(r_bad_ind.status_code, 400)
