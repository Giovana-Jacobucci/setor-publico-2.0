"""Testes operacionais completos do SEBRAE Aqui (SB01 a SB07 e SB09 automático)."""

from __future__ import annotations

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.models import CodigoSetor, DesfechoAtendimento, RamoAtividade
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class SebraeAttendanceTests(TestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_sb = create_user(
            matricula="SB-USR-1",
            nome="Atendente SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.col_pr = create_user(
            matricula="PR-USR-SB",
            nome="Atendente PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )
        self.client = APIClient()

    def test_sb09_automatic_excludes_procon_and_blocks_payload_tampering(self):
        # Registra primeiro um atendimento no PROCON para o mesmo CNPJ
        self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "11222333000181",
                    "razao_social": "Empresa SEBRAE Ltda",
                    "ramo_atividade": RamoAtividade.BELEZA_ESTETICA,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.PENDENTE,
                "campos_especificos": {"PC01": "Denúncia"},
            },
            format="json",
            **auth_headers(self.col_pr),
        )

        # Tentativa de manipular SB09 manualmente -> 400
        r_tamper = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {"cnpj": "11222333000181"},
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "SB01": "Orientação individual",
                    "SB02": "Marketing e vendas",
                    "SB03": "MEI",
                    "SB09": 99,
                },
            },
            format="json",
            **auth_headers(self.col_sb),
        )
        self.assertEqual(r_tamper.status_code, 400)
        self.assertIn("SB09", r_tamper.data["campos"])

        # Primeiro atendimento no SEBRAE: SB09 deve ser 0 (ignorando o PROCON)
        r_1 = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {"cnpj": "11222333000181"},
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "SB01": "Curso/oficina",
                    "SB02": "Finanças/fluxo de caixa",
                    "SB03": "MEI",
                    "SB05": 15,
                    "SB06": 120,
                    "SB07": "9.5",
                },
            },
            format="json",
            **auth_headers(self.col_sb),
        )
        self.assertEqual(r_1.status_code, 201)
        self.assertEqual(r_1.data["atendimento"]["campos_especificos"]["SB09"], 0)

        # Segundo atendimento no SEBRAE: SB09 deve ser 1
        r_2 = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {"cnpj": "11222333000181"},
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.RESOLVIDO,
                "campos_especificos": {
                    "SB01": "Formalização de MEI",
                    "SB02": "Formalização",
                    "SB03": "Informal",
                    "SB04": True,
                },
            },
            format="json",
            **auth_headers(self.col_sb),
        )
        self.assertEqual(r_2.status_code, 201)
        self.assertEqual(r_2.data["atendimento"]["campos_especificos"]["SB09"], 1)
