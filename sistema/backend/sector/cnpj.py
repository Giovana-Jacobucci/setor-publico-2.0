"""Normalização, formatação e validação oficial de CNPJ numérico ou alfanumérico (RNF19)."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError


_ALLOWED_MASK_RE = re.compile(r"[.\-/\s]")
_NORMALIZED_CNPJ_RE = re.compile(r"^[A-Z0-9]{12}[0-9]{2}$")


def normalize_cnpj(value: object) -> str:
    """Remove apenas caracteres de máscara permitidos (., -, /, espaço) e normaliza ASCII para maiúsculas."""
    text = str(value or "").strip()
    return _ALLOWED_MASK_RE.sub("", text).upper()


def format_cnpj(value: object) -> str:
    """Formata um CNPJ normalizado de 14 caracteres para apresentação visual (XX.XXX.XXX/XXXX-XX)."""
    cnpj = normalize_cnpj(value)
    if len(cnpj) != 14:
        return cnpj
    return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:14]}"


def cnpj_check_digits(base: str) -> str:
    """Calcula os dois dígitos verificadores módulo 11 conforme regra oficial da Receita Federal.

    Para CNPJ numérico e alfanumérico, cada caractere ASCII tem valor `ord(char) - 48`
    ('0'..'9' -> 0..9; 'A'..'Z' -> 17..42), com pesos 5..2, 9..2 e 6..2, 9..2.
    """
    if len(base) != 12 or not re.fullmatch(r"[A-Z0-9]{12}", base):
        raise ValidationError("A base do CNPJ deve conter exatamente 12 caracteres alfanuméricos ASCII.")

    digits = base
    for weights in (
        (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
        (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
    ):
        total = sum((ord(char) - 48) * weight for char, weight in zip(digits, weights))
        remainder = total % 11
        digits += str(0 if remainder < 2 else 11 - remainder)
    return digits[-2:]


def validate_cnpj(value: object) -> str:
    """Valida CNPJ numérico ou alfanumérico após normalização, retornando os 14 caracteres."""
    cnpj = normalize_cnpj(value)
    if not _NORMALIZED_CNPJ_RE.fullmatch(cnpj):
        raise ValidationError(
            "Informe um CNPJ válido de 14 caracteres alfanuméricos com dois dígitos numéricos finais."
        )
    if len(set(cnpj)) == 1:
        raise ValidationError("CNPJ inválido: sequência repetida não é permitida.")
    if cnpj_check_digits(cnpj[:12]) != cnpj[-2:]:
        raise ValidationError("CNPJ com dígitos verificadores inválidos.")
    return cnpj
