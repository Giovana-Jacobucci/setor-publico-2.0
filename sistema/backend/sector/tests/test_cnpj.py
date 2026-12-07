"""Testes independentes de normalização, formatação e validação de CNPJ (RNF19)."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from sector.cnpj import format_cnpj, normalize_cnpj, validate_cnpj


class CNPJValidationTests(SimpleTestCase):
    def test_valid_numeric_cnpj_with_and_without_mask_and_leading_zeros(self):
        self.assertEqual(validate_cnpj("11.222.333/0001-81"), "11222333000181")
        self.assertEqual(validate_cnpj("11222333000181"), "11222333000181")
        self.assertEqual(validate_cnpj("00.000.000/0001-91"), "00000000000191")
        self.assertEqual(format_cnpj("00000000000191"), "00.000.000/0001-91")

    def test_valid_alphanumeric_cnpj_official_vector_and_lowercase_normalization(self):
        # Vetor oficial da Receita Federal: 12ABC34501DE35
        self.assertEqual(validate_cnpj("12ABC34501DE35"), "12ABC34501DE35")
        self.assertEqual(validate_cnpj("12.abc.345/01de-35"), "12ABC34501DE35")
        self.assertEqual(normalize_cnpj(" 12.abc.345/01de-35 "), "12ABC34501DE35")

    def test_rejects_invalid_check_digits_repeated_digits_length_and_invalid_chars(self):
        invalid_vectors = [
            "",
            "11222333000182",  # DV inválido
            "12ABC34501DE36",  # DV alfanumérico inválido
            "00000000000000",  # sequência repetida
            "11111111111111",
            "1122233300018",   # curto
            "112223330001819", # longo
            "12ABC34501DE3A",  # DV não numérico
            "12@BC34501DE35",  # caractere inválido não deve ser descartado
        ]
        for vector in invalid_vectors:
            with self.subTest(vector=vector):
                with self.assertRaises(ValidationError):
                    validate_cnpj(vector)
