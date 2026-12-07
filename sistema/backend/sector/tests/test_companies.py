"""Testes de cadastro centralizado de Empresas, consulta por CNPJ e concorrência (RF29-RF31, RNF13)."""

from __future__ import annotations

from datetime import date
from threading import Barrier, Thread

from django.db import connections
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from sector.models import Atendimento, CodigoSetor, DesfechoAtendimento, Empresa, RamoAtividade
from sector.services import CompanyService
from users.models import NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class CompanyAndConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_sebrae = create_user(
            matricula="COL-SB-1",
            nome="Colaborador SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.col_bp = create_user(
            matricula="COL-BP-1",
            nome="Colaborador BP",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.BP],
        )
        self.col_procon = create_user(
            matricula="COL-PR-1",
            nome="Colaborador PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.PROCON],
        )
        self.secretario = create_user(
            matricula="SEC-COMP-1",
            nome="Secretário",
            nivel_acesso=NivelAcesso.SECRETARIO,
        )
        self.client = APIClient()

    def test_lookup_nonexistent_and_existing_company_and_procon_secrecy(self):
        r_new = self.client.get(
            "/api/v1/empresas/consultar/?cnpj=11.222.333/0001-81",
            **auth_headers(self.col_sebrae),
        )
        self.assertEqual(r_new.status_code, 200)
        self.assertFalse(r_new.data["encontrada"])
        self.assertEqual(r_new.data["cnpj"], "11222333000181")

        # Cria empresa via atendimento exclusivo do PROCON
        r_pr = self.client.post(
            "/api/v1/atendimentos/",
            {
                "empresa": {
                    "cnpj": "12ABC34501DE35",
                    "razao_social": "Empresa Reclamada X",
                    "ramo_atividade": RamoAtividade.VAREJO_GERAL,
                },
                "data_atendimento": date.today().isoformat(),
                "desfecho": DesfechoAtendimento.PENDENTE,
                "campos_especificos": {"PC01": "Reclamação (CIP)"},
            },
            format="json",
            **auth_headers(self.col_procon),
        )
        self.assertEqual(r_pr.status_code, 201)

        # Colaborador do SEBRAE consulta o mesmo CNPJ: não recebe aviso nem histórico do PROCON
        r_sb = self.client.get(
            "/api/v1/empresas/consultar/?cnpj=12ABC34501DE35",
            **auth_headers(self.col_sebrae),
        )
        self.assertEqual(r_sb.status_code, 200)
        self.assertTrue(r_sb.data["encontrada"])
        self.assertEqual(r_sb.data["setores_atendidos"], [])
        self.assertIsNone(r_sb.data["aviso_outros_setores"])
        self.assertEqual(r_sb.data["historico_resumido"], [])

        # Secretário vê o registro do PROCON
        r_sec = self.client.get(
            "/api/v1/empresas/consultar/?cnpj=12ABC34501DE35",
            **auth_headers(self.secretario),
        )
        self.assertEqual(r_sec.status_code, 200)
        self.assertEqual(len(r_sec.data["historico_resumido"]), 1)
        self.assertEqual(r_sec.data["historico_resumido"][0]["setor_codigo"], "PROCON")

    def test_concurrent_first_attendance_creates_single_company(self):
        cnpj = "11222333000181"
        barrier = Barrier(2)
        results = []
        errors = []

        def worker(user, campos):
            try:
                barrier.wait(timeout=5)
                c = APIClient()
                resp = c.post(
                    "/api/v1/atendimentos/",
                    {
                        "empresa": {
                            "cnpj": cnpj,
                            "razao_social": "Empresa Concorrente Ltda",
                            "ramo_atividade": RamoAtividade.INDUSTRIA_PRODUCAO,
                        },
                        "data_atendimento": date.today().isoformat(),
                        "desfecho": DesfechoAtendimento.RESOLVIDO,
                        "campos_especificos": campos,
                    },
                    format="json",
                    **auth_headers(user),
                )
                results.append(resp.status_code)
            except Exception as exc:  # pragma: no cover
                errors.append(str(exc))
            finally:
                connections.close_all()

        t1 = Thread(
            target=worker,
            args=(
                self.col_sebrae,
                {"SB01": "Orientação individual", "SB02": "Plano de negócio", "SB03": "MEI"},
            ),
        )
        t2 = Thread(
            target=worker,
            args=(
                self.col_bp,
                {
                    "BP01": "Consulta/simulação",
                    "BP04": "Capital de giro",
                    "BP06": date.today().isoformat(),
                    "BP10": 2,
                    "BP12": "Não sabe",
                },
            ),
        )
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)

        self.assertEqual(errors, [])
        self.assertEqual(results, [201, 201])
        self.assertEqual(Empresa.objects.filter(cnpj=cnpj).count(), 1)
        self.assertEqual(Atendimento.objects.filter(empresa__cnpj=cnpj).count(), 2)
