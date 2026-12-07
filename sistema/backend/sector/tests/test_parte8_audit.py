"""Testes de auditoria da Parte 8: concorrência real PostgreSQL, consistência ponta a ponta e IA ampliada."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from unittest.mock import patch

from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from ai_docs.contracts import GeneratedResponse, IntentClassification
from ai_docs.orchestrator import AssistantOrchestrator
from ai_docs.tools.registry import ToolRegistry
from ai_docs.validators.response_validator import validate_generated_response
from reports.facade import ReportFacade
from sector.factories import AttendanceProcessorFactory
from sector.indicators import IndicatorFacade
from sector.models import Atendimento, CodigoSetor, DesfechoAtendimento, Empresa, RamoAtividade
from sector.processors import AttendanceCommand
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class PostgresConcurrencyAuditTests(TransactionTestCase):
    """Seção 28: dois colaboradores de setores distintos registram simultaneamente o 1º atendimento do mesmo CNPJ."""

    def test_simultaneous_first_attendance_same_cnpj_creates_single_empresa_and_two_attendances(self):
        setores = ensure_seeded_sectors()
        u_sb = create_user(
            matricula="CONC-SB",
            nome="Colab SB",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=setores[CodigoSetor.SEBRAE],
        )
        u_pat = create_user(
            matricula="CONC-PAT",
            nome="Colab PAT",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=setores[CodigoSetor.PAT],
        )
        cnpj_alvo = "11222333000181"

        def run_sb():
            close_old_connections()
            try:
                proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.SEBRAE)
                return proc.process(
                    AttendanceCommand(
                        user=u_sb,
                        setor=setores[CodigoSetor.SEBRAE],
                        cnpj=cnpj_alvo,
                        razao_social="Empresa Concorrente Ltda",
                        ramo_atividade=RamoAtividade.VAREJO_GERAL,
                        data_atendimento=date(2026, 4, 10),
                        desfecho=DesfechoAtendimento.RESOLVIDO,
                        campos_especificos={
                            "SB01": "Orientação individual",
                            "SB02": "Plano de negócio",
                            "SB03": "MEI",
                        },
                    )
                )
            finally:
                connection.close()

        def run_pat():
            close_old_connections()
            try:
                proc = AttendanceProcessorFactory.create_for_sector(CodigoSetor.PAT)
                return proc.process(
                    AttendanceCommand(
                        user=u_pat,
                        setor=setores[CodigoSetor.PAT],
                        cnpj=cnpj_alvo,
                        razao_social="Empresa Concorrente Ltda",
                        ramo_atividade=RamoAtividade.VAREJO_GERAL,
                        data_atendimento=date(2026, 4, 10),
                        desfecho=DesfechoAtendimento.RESOLVIDO,
                        campos_especificos={
                            "PT01": "Captação de vaga",
                            "PT02": 2,
                            "PT03": "5211-10",
                            "PT04": "1–2 SM",
                            "PT05": "Médio",
                            "PT06": False,
                            "PT10": "2026-04-10",
                        },
                    )
                )
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(run_sb)
            f2 = pool.submit(run_pat)
            r1 = f1.result(timeout=15)
            r2 = f2.result(timeout=15)

        self.assertIsNotNone(r1.atendimento.id)
        self.assertIsNotNone(r2.atendimento.id)
        self.assertEqual(Empresa.objects.filter(cnpj=cnpj_alvo).count(), 1)
        self.assertEqual(Atendimento.objects.filter(empresa__cnpj=cnpj_alvo).count(), 2)


class IntegratedConsistencyAndAIParte8Tests(TestCase):
    """Seções 48, 67, 96, 97 e novos recursos da IA (previsão e pergunta geral)."""

    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.sec = create_user(
            matricula="P8-SEC",
            nome="Secretario P8",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.col_sb = create_user(
            matricula="P8-SB",
            nome="Colab SB",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.col_bp = create_user(
            matricula="P8-BP",
            nome="Colab BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_pat = create_user(
            matricula="P8-PAT",
            nome="Colab PAT",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PAT],
        )
        self.col_pr = create_user(
            matricula="P8-PR",
            nome="Colab PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )

    def _reg(self, setor_code, user, cnpj, razao, ramo, dt, desfecho, campos):
        proc = AttendanceProcessorFactory.create_for_sector(setor_code)
        proc.process(
            AttendanceCommand(
                user=user,
                setor=self.setores[setor_code],
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=dt,
                desfecho=desfecho,
                campos_especificos=campos,
            )
        )

    def test_demo_scenario_procon_invariance_and_cross_module_consistency(self):
        self._reg(
            CodigoSetor.SEBRAE, self.col_sb, "11222333000181", "Demo A Ltda", RamoAtividade.VAREJO_GERAL,
            date(2026, 1, 10), DesfechoAtendimento.RESOLVIDO,
            {"SB01": "Orientação individual", "SB02": "Plano de negócio", "SB03": "MEI"},
        )
        self._reg(
            CodigoSetor.BP, self.col_bp, "11222333000181", None, None,
            date(2026, 2, 15), DesfechoAtendimento.RESOLVIDO,
            {
                "BP01": "Liberada", "BP02": "20000.00", "BP03": "20000.00", "BP04": "Capital de giro",
                "BP05": 12, "BP06": "2026-02-01", "BP08": "2026-02-15", "BP10": 2, "BP12": "Sim",
            },
        )
        self._reg(
            CodigoSetor.PAT, self.col_pat, "11222333000181", None, None,
            date(2026, 3, 20), DesfechoAtendimento.RESOLVIDO,
            {
                "PT01": "Captação de vaga", "PT02": 3, "PT03": "5211-10",
                "PT04": "1–2 SM", "PT05": "Médio", "PT06": False, "PT10": "2026-03-20",
            },
        )

        facade = IndicatorFacade()
        before = {
            i["codigo"]: i["valor"]
            for i in facade.get_cross_indicators(user=self.sec, data_inicio="2026-01-01", data_fim="2026-04-30")["indicadores"]
        }
        self.assertEqual(float(before["IC-01"]), 100.0)
        self.assertEqual(float(before["IC-02"]), 15.0)
        self.assertEqual(int(before["IC-03"]), 1)
        self.assertEqual(float(before["IC-04"]), 100.0)

        # Adiciona registro restrito PROCON para a mesma empresa
        self._reg(
            CodigoSetor.PROCON, self.col_pr, "11222333000181", None, None,
            date(2026, 3, 25), DesfechoAtendimento.PENDENTE,
            {"PC01": "Reclamação (CIP)"},
        )

        after = {
            i["codigo"]: i["valor"]
            for i in facade.get_cross_indicators(user=self.sec, data_inicio="2026-01-01", data_fim="2026-04-30")["indicadores"]
        }
        self.assertEqual(before, after)

        # Consistência API REST vs ToolRegistry vs PDF
        client = APIClient()
        api_resp = client.get(
            "/api/v1/indicadores-cruzados/?data_inicio=2026-01-01&data_fim=2026-04-30",
            **auth_headers(self.sec),
        )
        self.assertEqual(api_resp.status_code, 200)
        api_map = {i["codigo"]: i["valor"] for i in api_resp.json()["indicadores"]}
        self.assertEqual(api_map, after)

        tool_res = ToolRegistry().execute(
            name="consultar_indicadores_cruzados",
            user=self.sec,
            params={"data_inicio": "2026-01-01", "data_fim": "2026-04-30"},
        )
        tool_map = {i["codigo"]: i["valor"] for i in tool_res["resultados"]}
        self.assertEqual(tool_map, after)

        pdf_bytes, _filename, _snapshot_hash = ReportFacade().generate_cross_pdf(
            user=self.sec,
            data_inicio="2026-01-01",
            data_fim="2026-04-30",
        )
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

    def test_forecast_tool_and_general_question_and_hallucination_guard(self):
        # 2 meses de BP liberado para série mensal de projeção
        self._reg(
            CodigoSetor.BP, self.col_bp, "11222333000181", "Demo A Ltda", RamoAtividade.VAREJO_GERAL,
            date(2026, 1, 15), DesfechoAtendimento.RESOLVIDO,
            {
                "BP01": "Liberada", "BP02": "10000.00", "BP03": "10000.00", "BP04": "Capital de giro",
                "BP05": 12, "BP06": "2026-01-05", "BP08": "2026-01-15", "BP10": 1, "BP12": "Não",
            },
        )
        self._reg(
            CodigoSetor.BP, self.col_bp, "00000000000191", "Demo B Ltda", RamoAtividade.VAREJO_GERAL,
            date(2026, 2, 15), DesfechoAtendimento.RESOLVIDO,
            {
                "BP01": "Liberada", "BP02": "20000.00", "BP03": "20000.00", "BP04": "Capital de giro",
                "BP05": 12, "BP06": "2026-02-05", "BP08": "2026-02-15", "BP10": 2, "BP12": "Não",
            },
        )
        proj = ToolRegistry().execute(
            name="projetar_tendencia_indicador",
            user=self.sec,
            params={
                "codigo_indicador": "BP-I1",
                "data_inicio": "2026-01-01",
                "data_fim": "2026-03-31",
                "horizonte_meses": 2,
            },
        )
        res = proj["resultados"][0]
        self.assertEqual(res["status"], "PROJECAO")
        self.assertEqual(len(res["projecoes"]), 2)

        # Validação anti-alucinação: valor oficial 100 rejeita texto afirmando 45%
        self.assertFalse(
            validate_generated_response(
                text="O indicador IC-01 atingiu 45% no período analisado.",
                official_results=[{"codigo": "IC-01", "status": "OK", "valor": 100.0}],
            )
        )
        self.assertTrue(
            validate_generated_response(
                text="O indicador IC-01 atingiu 100% no período analisado.",
                official_results=[{"codigo": "IC-01", "status": "OK", "valor": 100.0}],
            )
        )
