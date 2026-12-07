"""Testes da política centralizada de senhas Composite (RNF10)."""

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from users.validators import normalize_security_answer, validar_senha


class PasswordPolicyCompositeTests(SimpleTestCase):
    def test_valid_password_passes(self):
        self.assertEqual(validar_senha("SenhaForte1!"), "SenhaForte1!")

    def test_rejects_missing_criteria_with_clear_messages(self):
        cases = [
            ("", "obrigatória"),
            ("Ab1!", "6 caracteres"),
            ("senhaforte1!", "maiúscula"),
            ("SENHAFORTE1!", "minúscula"),
            ("SenhaForte!", "número"),
            ("SenhaForte1", "caractere especial"),
        ]
        for pwd, expected_substr in cases:
            with self.subTest(pwd=pwd):
                with self.assertRaises(ValidationError) as ctx:
                    validar_senha(pwd)
                self.assertIn(expected_substr, str(ctx.exception))

    def test_security_answer_normalization_is_consistent(self):
        self.assertEqual(
            normalize_security_answer("  Iracemápolis   SP "),
            normalize_security_answer("iracemápolis sp"),
        )
