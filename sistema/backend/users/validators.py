"""Política centralizada de senhas (RNF10) e normalizadores de domínio do módulo de usuários.

Aplica o padrão GoF **Composite** para compor regras individuais de senha de maneira
uniforme e reutilizável em todos os fluxos:
- Cadastro pelo Secretário;
- Primeiro acesso;
- Alteração de senha;
- Recuperação por frase de segurança;
- Comando bootstrap_secretario.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Protocol

from rest_framework.exceptions import ValidationError


class PasswordRule(Protocol):
    """Contrato do padrão Composite para validação de política de senhas."""

    def validate(self, password: str) -> list[str]:
        ...


class MinimumLengthRule:
    def __init__(self, min_length: int = 6) -> None:
        self.min_length = min_length

    def validate(self, password: str) -> list[str]:
        if len(password) < self.min_length:
            return [f"A senha precisa possuir pelo menos {self.min_length} caracteres."]
        return []


class UppercaseRule:
    def validate(self, password: str) -> list[str]:
        if not re.search(r"[A-Z]", password):
            return ["A senha precisa conter uma letra maiúscula."]
        return []


class LowercaseRule:
    def validate(self, password: str) -> list[str]:
        if not re.search(r"[a-z]", password):
            return ["A senha precisa conter uma letra minúscula."]
        return []


class NumericCharacterRule:
    def validate(self, password: str) -> list[str]:
        if not re.search(r"\d", password):
            return ["A senha precisa conter um número."]
        return []


class SpecialCharacterRule:
    def validate(self, password: str) -> list[str]:
        if not re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=\\/\[\];\'`~]', password):
            return ["A senha precisa conter um caractere especial."]
        return []


class AllOfPasswordRules:
    """Nó composto (Composite) que agrega todas as regras de senha vigentes."""

    def __init__(self, rules: tuple[PasswordRule, ...]) -> None:
        self.rules = rules

    def validate(self, password: str) -> list[str]:
        errors: list[str] = []
        for rule in self.rules:
            errors.extend(rule.validate(password))
        return errors


OFFICIAL_PASSWORD_POLICY = AllOfPasswordRules(
    rules=(
        MinimumLengthRule(6),
        UppercaseRule(),
        LowercaseRule(),
        NumericCharacterRule(),
        SpecialCharacterRule(),
    )
)


def validar_senha(senha: str | None) -> str:
    """Validação única oficial da política de senhas do SIGDEI (RNF10)."""
    if not isinstance(senha, str) or not senha:
        raise ValidationError("A senha é obrigatória.")
    errors = OFFICIAL_PASSWORD_POLICY.validate(senha)
    if errors:
        raise ValidationError(errors[0] if len(errors) == 1 else errors)
    return senha


def normalize_matricula(matricula: str | None) -> str:
    """Normaliza matrícula preservando zeros à esquerda e removendo apenas espaços externos."""
    return str(matricula or "").strip()


def normalize_security_answer(resposta: str | None) -> str:
    """Normalização determinística usada tanto no cadastro quanto na verificação da resposta (RF09)."""
    raw = str(resposta or "").strip()
    collapsed = re.sub(r"\s+", " ", raw)
    decomposed = unicodedata.normalize("NFKC", collapsed)
    return decomposed.casefold()
