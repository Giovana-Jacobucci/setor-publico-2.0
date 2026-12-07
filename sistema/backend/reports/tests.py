"""Testes reais de geração PDF (ReportLab), consistência, permissões e versão de atualização (Parte 6)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.factories import AttendanceProcessorFactory
from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from sector.processors import AttendanceCommand
from sector.tests.helpers import auth_headers, create_user, ensure_seeded_sectors
from users.models import AuditoriaSeguranca, NivelAcesso


class ReportsAndPdfTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.secretario = create_user(
            matricula="REP-SEC",
            nome="Secretário Relatórios",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.ges_bp = create_user(
            matricula="REP-GES-BP",
            nome="Gestor BP",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_bp = create_user(
            matricula="REP-COL-BP",
            nome="Colaborador BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_pr = create_user(
            matricula="REP-COL-PR",
            nome="Colaborador PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )
        self.client = APIClient()

        proc_bp = AttendanceProcessorFactory.create_for_sector(CodigoSetor.BP)
        proc_bp.process(
            AttendanceCommand(
                user=self.col_bp,
                setor=self.setores[CodigoSetor.BP],
                cnpj="11222333000181",
                razao_social="Empresa Relatório Ltda",
                ramo_atividade=RamoAtividade.VAREJO_GERAL,
                data_atendimento=date(2026, 6, 10),
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos={
                    "BP01": "Liberada",
                    "BP02": "25000.00",
                    "BP03": "20000.00",
                    "BP04": "Capital de giro",
                    "BP05": 12,
                    "BP06": "2026-06-01",
                    "BP07": "2026-06-05",
                    "BP08": "2026-06-10",
                    "BP10": 4,
                    "BP12": "Não",
                },
            )
        )
        proc_pr = AttendanceProcessorFactory.create_for_sector(CodigoSetor.PROCON)
        proc_pr.process(
            AttendanceCommand(
                user=self.col_pr,
                setor=self.setores[CodigoSetor.PROCON],
                cnpj="12ABC34501DE35",
                razao_social="Fornecedor Sigiloso",
                ramo_atividade=RamoAtividade.OUTROS,
                data_atendimento=date(2026, 6, 12),
                desfecho=DesfechoAtendimento.PENDENTE,
                campos_especificos={"PC01": "Reclamação (CIP)"},
            )
        )

    def test_sector_and_cross_pdf_generation_consistency_and_audit(self):
        qs = "data_inicio=2026-06-01&data_fim=2026-06-30"

        # 1. JSON setorial e PDF setorial possuem mesmo snapshot_hash
        r_json = self.client.get(f"/api/v1/relatorios/setorial/?{qs}", **auth_headers(self.ges_bp))
        self.assertEqual(r_json.status_code, 200)
        r_pdf = self.client.get(f"/api/v1/relatorios/setorial/pdf/?{qs}", **auth_headers(self.ges_bp))
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")
        self.assertTrue(r_pdf.content.startswith(b"%PDF-"))
        self.assertGreater(len(r_pdf.content), 1200)
        self.assertIn("SIGDEI_Banco_do_Povo_2026-06-01_a_2026-06-30.pdf", r_pdf["Content-Disposition"])
        self.assertEqual(r_pdf["X-SIGDEI-Snapshot-Hash"], r_json.data["snapshot_hash"])

        # 2. PDF estratégico de impacto cruzado (Secretário e Gestor)
        r_cross_pdf = self.client.get(
            f"/api/v1/relatorios/impacto-cruzado/pdf/?{qs}",
            **auth_headers(self.secretario),
        )
        self.assertEqual(r_cross_pdf.status_code, 200)
        self.assertTrue(r_cross_pdf.content.startswith(b"%PDF-"))
        self.assertIn("SIGDEI_Impacto_Cruzado_2026-06-01_a_2026-06-30.pdf", r_cross_pdf["Content-Disposition"])
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="EXPORTACAO_RELATORIO_CRUZADO", status="SUCESSO").exists()
        )

    def test_report_permissions_and_version_bump_after_attendance(self):
        qs = "data_inicio=2026-06-01&data_fim=2026-06-30"
        # Colaborador não acessa relatório cruzado nem PDF cruzado
        self.assertEqual(
            self.client.get(f"/api/v1/relatorios/impacto-cruzado/?{qs}", **auth_headers(self.col_bp)).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/relatorios/impacto-cruzado/pdf/?{qs}", **auth_headers(self.col_bp)).status_code,
            403,
        )
        # Gestor BP não exporta PAT
        self.assertEqual(
            self.client.get(f"/api/v1/relatorios/setorial/pdf/?setor=PAT&{qs}", **auth_headers(self.ges_bp)).status_code,
            403,
        )
        # Não autenticado -> 401
        self.assertEqual(self.client.get(f"/api/v1/relatorios/setorial/pdf/?{qs}").status_code, 401)

        # Versão de atualização automática muda após novo atendimento confirmado
        v1 = self.client.get("/api/v1/indicadores/versao/", **auth_headers(self.ges_bp)).data["versao_dados"]
        proc_bp = AttendanceProcessorFactory.create_for_sector(CodigoSetor.BP)
        proc_bp.process(
            AttendanceCommand(
                user=self.col_bp,
                setor=self.setores[CodigoSetor.BP],
                cnpj="11222333000181",
                razao_social=None,
                ramo_atividade=None,
                data_atendimento=date(2026, 6, 15),
                desfecho=DesfechoAtendimento.RESOLVIDO,
                campos_especificos={
                    "BP01": "Consulta/simulação",
                    "BP04": "Capital de giro",
                    "BP06": "2026-06-15",
                    "BP10": 3,
                    "BP12": "Sim",
                },
            )
        )
        v2 = self.client.get("/api/v1/indicadores/versao/", **auth_headers(self.ges_bp)).data["versao_dados"]
        self.assertNotEqual(v1, v2)
