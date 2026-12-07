"""Testes da Matriz Oficial de Permissões e remoção do perfil Administrador legado (Seções 8, 9 e 43)."""

from types import SimpleNamespace

from django.test import TestCase

from users.policies import (
    can_access_assistant,
    can_access_cross_indicators,
    can_access_procon_records,
    can_configure_indicators,
    can_manage_users,
    can_view_sector,
    can_view_sector_users,
)

from .helpers import create_all_role_matrix_users, ensure_official_sectors


class PermissionsMatrixTests(TestCase):
    def setUp(self):
        self.sectors = ensure_official_sectors()
        self.users = create_all_role_matrix_users()

    def test_secretario_has_global_business_permissions(self):
        sec = self.users["secretario"]
        self.assertTrue(can_manage_users(sec))
        self.assertTrue(can_view_sector_users(sec))
        self.assertTrue(can_access_cross_indicators(sec))
        self.assertTrue(can_access_assistant(sec))
        self.assertTrue(can_access_procon_records(sec))
        for code, sector in self.sectors.items():
            self.assertTrue(can_view_sector(sec, sector), f"Secretário deveria ver {code}")
            self.assertTrue(can_configure_indicators(sec, sector))

    def test_gestores_have_sector_scope_plus_cross_and_assistant_but_not_user_mgmt(self):
        for code in ("BP", "PAT", "SEBRAE", "PROCON"):
            gestor = self.users[f"gestor_{'sebrae' if code == 'SEBRAE' else code.lower()}"]
            self.assertFalse(can_manage_users(gestor))
            self.assertTrue(can_view_sector_users(gestor))
            self.assertTrue(can_access_cross_indicators(gestor))
            self.assertTrue(can_access_assistant(gestor))
            self.assertEqual(can_access_procon_records(gestor), code == "PROCON")

            for target_code, target_sector in self.sectors.items():
                self.assertEqual(can_view_sector(gestor, target_sector), target_code == code)
                expected_cfg = (target_code == code) and (code != "PROCON")
                self.assertEqual(can_configure_indicators(gestor, target_sector), expected_cfg)

    def test_colaboradores_are_blocked_from_management_cross_assistant_and_other_sectors(self):
        for code in ("BP", "PAT", "SEBRAE", "PROCON"):
            colab = self.users[f"colab_{'sebrae' if code == 'SEBRAE' else code.lower()}"]
            self.assertFalse(can_manage_users(colab))
            self.assertFalse(can_view_sector_users(colab))
            self.assertFalse(can_access_cross_indicators(colab))
            self.assertFalse(can_access_assistant(colab))
            self.assertFalse(can_configure_indicators(colab, self.sectors[code]))
            self.assertEqual(can_access_procon_records(colab), code == "PROCON")

            for target_code, target_sector in self.sectors.items():
                self.assertEqual(can_view_sector(colab, target_sector), target_code == code)

    def test_legacy_administrador_and_django_superuser_flag_do_not_grant_business_access(self):
        legacy_admin = SimpleNamespace(
            is_authenticated=True,
            ativo=True,
            primeiro_acesso=False,
            nivel_acesso="Administrador",
            is_superuser=True,
            is_staff=True,
            id_setor_id=None,
            id_setor=None,
        )
        self.assertFalse(can_manage_users(legacy_admin))
        self.assertFalse(can_view_sector_users(legacy_admin))
        self.assertFalse(can_access_cross_indicators(legacy_admin))
        self.assertFalse(can_access_assistant(legacy_admin))
        self.assertFalse(can_access_procon_records(legacy_admin))
        self.assertFalse(can_view_sector(legacy_admin, self.sectors["BP"]))
