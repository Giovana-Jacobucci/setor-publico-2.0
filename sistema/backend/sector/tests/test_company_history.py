"""Testes de histórico compartilhado de empresas, avisos e permissões (RF31, RF41, RNF17)."""

from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class CompanyHistoryAndPermissionsTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_sb = create_user(
            matricula="HIS-SB-1",
            nome="Col SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.col_bp = create_user(
            matricula="HIS-BP-1",
            nome="Col BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.ges_pat = create_user(
            matricula="HIS-PAT-1",
            nome="Gestor PAT",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=self.setores[CodigoSetor.PAT],
        )
        self.col_pr = create_user(
            matricula="HIS-PR-1",
            nome="Col PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )
        self.secretario = create_user(
            matricula="HIS-SEC-1",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.client = APIClient()

    def test_shared_history_projects_only_summary_and_hides_procon_from_fomento(self):
        hoje = date.today()
        cnpj = "11222333000181"
        r1 = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": cnpj,
                    "razao_social": "Empresa Multissetor S.A.",
                    "ramo_atividade": RamoAtividade.TECNOLOGIA_INFORMATICA,
                },
                "data_atendimento": (hoje - timedelta(days=5)).isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "SB01": "Consultoria",
                    "SB02": "Acesso a crédito",
                    "SB03": "ME/EPP",
                },
            },
            format="json",
            **auth_headers(self.col_sb),
        )
        self.assertEqual(r1.status_code, 201)
        emp_id = r1.data["atendimento"]["empresa"]["id"]

        r2 = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {"cnpj": cnpj},
                "data_atendimento": (hoje - timedelta(days=2)).isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "BP01": "Liberada",
                    "BP02": "20000.00",
                    "BP03": "15000.00",
                    "BP04": "Capital de giro",
                    "BP05": 12,
                    "BP06": (hoje - timedelta(days=4)).isoformat(),
                    "BP07": (hoje - timedelta(days=3)).isoformat(),
                    "BP08": (hoje - timedelta(days=2)).isoformat(),
                    "BP10": 5,
                    "BP12": "Sim",
                },
            },
            format="json",
            **auth_headers(self.col_bp),
        )
        self.assertEqual(r2.status_code, 201)

        r3 = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {"cnpj": cnpj},
                "data_atendimento": hoje.isoformat(),
                "desfecho": DesfechoAtendimento.PENDENTE,
                "campos_especificos": {"PC01": "Reclamação (CIP)"},
            },
            format="json",
            **auth_headers(self.col_pr),
        )
        self.assertEqual(r3.status_code, 201)

        # Gestor do PAT consulta histórico: vê apenas SEBRAE e BP (sem valores financeiros do BP e sem PROCON)
        r_hist_pat = self.client.get(
            f"/api/v1/empresas/{emp_id}/historico/",
            **auth_headers(self.ges_pat),
        )
        self.assertEqual(r_hist_pat.status_code, 200)
        self.assertEqual(r_hist_pat.data["count"], 2)
        codigos = {item["setor_codigo"] for item in r_hist_pat.data["results"]}
        self.assertEqual(codigos, {"SEBRAE", "BP"})
        for item in r_hist_pat.data["results"]:
            self.assertEqual(
                set(item.keys()),
                {"id", "data_atendimento", "setor_codigo", "setor_nome", "tipo_atendimento", "desfecho"},
            )

        # Aviso para o PAT cita apenas BP e SEBRAE
        r_lookup_pat = self.client.get(
            f"/api/v1/empresas/consultar/?cnpj={cnpj}",
            **auth_headers(self.ges_pat),
        )
        self.assertIn("Banco do Povo", r_lookup_pat.data["aviso_outros_setores"])
        self.assertIn("SEBRAE Aqui", r_lookup_pat.data["aviso_outros_setores"])
        self.assertNotIn("PROCON", r_lookup_pat.data["aviso_outros_setores"])

        # Secretário vê todos os 3
        r_hist_sec = self.client.get(
            f"/api/v1/empresas/{emp_id}/historico/",
            **auth_headers(self.secretario),
        )
        self.assertEqual(r_hist_sec.data["count"], 3)

        # Requisição não autenticada -> 401
        self.assertEqual(self.client.get(f"/api/v1/empresas/{emp_id}/historico/").status_code, 401)
