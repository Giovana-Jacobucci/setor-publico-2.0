"""Testes transacionais reais, idempotência, auditoria e padrão Observer pós-commit."""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

from django.test import TransactionTestCase
from rest_framework.test import APIClient

from sector.events import DomainEventBus
from sector.models import Atendimento, CodigoSetor, DesfechoAtendimento, Empresa, RamoAtividade, ValorCampoAtendimento
from sector.processors import AttendanceCommand, BaseAttendanceProcessor
from users.models import AuditoriaSeguranca, NivelAcesso

from .helpers import auth_headers, create_user, ensure_seeded_sectors


class TransactionsAndObserverTests(TransactionTestCase):
    def setUp(self):
        self.setores = ensure_seeded_sectors()
        self.col_sb = create_user(
            matricula="TX-SB-1",
            nome="Atendente SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=self.setores[CodigoSetor.SEBRAE],
        )
        self.client = APIClient()

    def test_idempotency_prevents_double_click_duplicate_while_allowing_multiple_legitimate_same_day(self):
        payload = {
            "empresa": {
                "cnpj": "11222333000181",
                "razao_social": "Empresa Idempotente Ltda",
                "ramo_atividade": RamoAtividade.OUTROS,
            },
            "data_atendimento": date.today().isoformat(),
            "desfecho": DesfechoAtendimento.RESOLVIDO,
            "campos_especificos": {
                "SB01": "Orientação individual",
                "SB02": "Tributário",
                "SB03": "MEI",
            },
        }
        headers = {**auth_headers(self.col_sb), "HTTP_IDEMPOTENCY_KEY": "req-uuid-123"}
        r1 = self.client.post("/api/v1/atendimentos/", payload, format="json", **headers)
        r2 = self.client.post("/api/v1/atendimentos/", payload, format="json", **headers)
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r1.data["atendimento"]["id"], r2.data["atendimento"]["id"])
        self.assertEqual(Atendimento.objects.count(), 1)

        # Novo atendimento legítimo no mesmo dia com outra chave (ou sem chave) deve ser permitido
        r3 = self.client.post(
            "/api/v1/atendimentos/",
            payload,
            format="json",
            **{**auth_headers(self.col_sb), "HTTP_IDEMPOTENCY_KEY": "req-uuid-456"},
        )
        self.assertEqual(r3.status_code, 201)
        self.assertEqual(Atendimento.objects.count(), 2)

    def test_rollback_leaves_no_orphans_and_does_not_publish_observer_event(self):
        bus = DomainEventBus()
        observed = []
        bus.subscribe(observed.append)

        processor = BaseAttendanceProcessor(event_bus=bus)
        cmd = AttendanceCommand(
            user=self.col_sb,
            setor=self.setores[CodigoSetor.SEBRAE],
            cnpj="11222333000181",
            razao_social="Empresa Rollback",
            ramo_atividade=RamoAtividade.OUTROS,
            data_atendimento=date.today(),
            desfecho=DesfechoAtendimento.RESOLVIDO,
            campos_especificos={
                "SB01": "Orientação individual",
                "SB02": "Tributário",
                "SB03": "MEI",
            },
        )

        with patch.object(processor, "_persist_audit", side_effect=RuntimeError("Falha simulada de auditoria")):
            with self.assertRaises(RuntimeError):
                processor.process(cmd)

        self.assertEqual(Empresa.objects.count(), 0)
        self.assertEqual(Atendimento.objects.count(), 0)
        self.assertEqual(ValorCampoAtendimento.objects.count(), 0)
        self.assertEqual(observed, [])

        # Execução válida publica evento pós-commit e grava auditoria
        res = processor.process(cmd)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0].atendimento_id, res.atendimento.pk)
        self.assertEqual(observed[0].setor_codigo, "SEBRAE")
        self.assertTrue(
            AuditoriaSeguranca.objects.filter(tipo_operacao="REGISTRO_ATENDIMENTO", status="SUCESSO").exists()
        )
