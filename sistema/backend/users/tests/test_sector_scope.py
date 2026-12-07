"""Testes de segregação setorial, proteção IDOR e sigilo PROCON (Seções 19, 20, 43 e 44)."""

from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from sector.cnpj import cnpj_check_digits
from sector.models import Atendimento, DesfechoAtendimento, Empresa, RamoAtividade
from users.policies import (
    filter_procon_records,
    get_authorized_sectors,
    mask_procon_sector_in_shared_history,
)

from .helpers import create_all_role_matrix_users, ensure_official_sectors


class SectorScopeAndProconTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.sectors = ensure_official_sectors()
        self.users = create_all_role_matrix_users()

    def test_sector_detail_endpoint_prevents_idor_for_gestor_and_colaborador(self):
        # Gestor do BP não pode consultar detalhes do setor PAT nem PROCON por ID na URL
        self.client.force_authenticate(user=self.users["gestor_bp"])
        self.assertEqual(
            self.client.get(f"/api/v1/setores/{self.sectors['BP'].id_setor}/").status_code, 200
        )
        self.assertEqual(
            self.client.get(f"/api/v1/setores/{self.sectors['PAT'].id_setor}/").status_code, 404
        )
        self.assertEqual(
            self.client.get(f"/api/v1/setores/{self.sectors['PROCON'].id_setor}/").status_code, 404
        )

        # Secretário vê todos os 4 setores
        self.client.force_authenticate(user=self.users["secretario"])
        r_sec = self.client.get("/api/v1/setores/")
        self.assertEqual(r_sec.status_code, 200)
        self.assertEqual(len(r_sec.data), 4)

    def test_user_detail_endpoint_prevents_horizontal_idor_and_privilege_escalation(self):
        # Gestor BP não pode ver ou editar usuário do PAT
        self.client.force_authenticate(user=self.users["gestor_bp"])
        pat_user = self.users["colab_pat"]
        self.assertEqual(self.client.get(f"/api/v1/usuarios/{pat_user.id_usuario}/").status_code, 404)

        # Colaborador não altera próprio nível de acesso nem setor via PATCH
        colab = self.users["colab_bp"]
        self.client.force_authenticate(user=colab)
        r_escalate = self.client.patch(
            f"/api/v1/usuarios/{colab.id_usuario}/",
            {"nivel_acesso": "Secretário"},
            format="json",
        )
        self.assertEqual(r_escalate.status_code, 403)
        r_other = self.client.get(f"/api/v1/usuarios/{pat_user.id_usuario}/")
        self.assertEqual(r_other.status_code, 404)

    def test_procon_records_policy_isolates_complaints_from_other_sectors(self):
        base = "998887770001"
        emp = Empresa.objects.create(
            cnpj=base + cnpj_check_digits(base),
            razao_social="Fornecedor Exemplo",
            ramo_atividade=RamoAtividade.VAREJO_GERAL,
        )
        Atendimento.objects.create(
            empresa=emp,
            setor=self.sectors["SEBRAE"],
            colaborador=self.users["colab_sebrae"],
            data_atendimento=date(2026, 10, 5),
            desfecho=DesfechoAtendimento.RESOLVIDO,
        )
        Atendimento.objects.create(
            empresa=emp,
            setor=self.sectors["PROCON"],
            colaborador=self.users["colab_procon"],
            data_atendimento=date(2026, 10, 6),
            desfecho=DesfechoAtendimento.PENDENTE,
        )

        all_att = Atendimento.objects.all()

        # Secretário, Gestor PROCON e Colaborador PROCON enxergam o registro PROCON
        for key in ("secretario", "gestor_procon", "colab_procon"):
            filtered = filter_procon_records(self.users[key], all_att)
            self.assertEqual(filtered.count(), 2)
            self.assertIn(
                "PROCON",
                mask_procon_sector_in_shared_history(self.users[key], ["SEBRAE", "PROCON"]),
            )

        # Demais setores (BP, PAT, SEBRAE) nunca enxergam vínculo com PROCON
        for key in ("gestor_bp", "colab_bp", "gestor_pat", "colab_pat", "gestor_sebrae", "colab_sebrae"):
            filtered = filter_procon_records(self.users[key], all_att)
            self.assertEqual(filtered.count(), 1)
            self.assertEqual(filtered.first().setor.codigo, "SEBRAE")
            self.assertEqual(
                mask_procon_sector_in_shared_history(self.users[key], ["SEBRAE", "PROCON"]),
                ["SEBRAE"],
            )

    def test_get_authorized_sectors_respects_profile(self):
        self.assertEqual(get_authorized_sectors(self.users["secretario"]).count(), 4)
        self.assertEqual(list(get_authorized_sectors(self.users["gestor_pat"]).values_list("codigo", flat=True)), ["PAT"])
        self.assertEqual(list(get_authorized_sectors(self.users["colab_sebrae"]).values_list("codigo", flat=True)), ["SEBRAE"])
