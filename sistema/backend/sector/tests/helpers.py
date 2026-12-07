"""Helpers compartilhados para os testes da Parte 4 em PostgreSQL real."""

from __future__ import annotations

import bcrypt
from django.core.management import call_command

from sector.models import Sector
from users.models import Users
from users.services.session_service import SessionService


def ensure_seeded_sectors() -> dict[str, Sector]:
    if Sector.objects.count() < 4:
        call_command("seed_initial")
    return {s.codigo: s for s in Sector.objects.all()}


def create_user(
    *,
    matricula: str,
    nome: str,
    nivel_acesso: str,
    setor: Sector | None = None,
    primeiro_acesso: bool = False,
    ativo: bool = True,
) -> Users:
    return Users.objects.create(
        matricula=matricula,
        nome=nome,
        senha_hash=bcrypt.hashpw(b"Teste@SIGDEI2026", bcrypt.gensalt()).decode("utf-8"),
        nivel_acesso=nivel_acesso,
        id_setor=setor,
        funcao=nivel_acesso,
        primeiro_acesso=primeiro_acesso,
        ativo=ativo,
    )


def auth_headers(user: Users) -> dict[str, str]:
    tokens = SessionService().issue_session(user=user)
    return {"HTTP_AUTHORIZATION": f"Bearer {tokens['access']}"}
