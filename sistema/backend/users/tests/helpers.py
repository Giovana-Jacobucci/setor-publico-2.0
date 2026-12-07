"""Factories de teste para os perfis e setores oficiais do SIGDEI (Seção 43)."""

from __future__ import annotations

from io import StringIO

import bcrypt
from django.core.management import call_command

from sector.models import Sector
from users.models import NivelAcesso, Users
from users.validators import normalize_security_answer


DEFAULT_PASSWORD = "SenhaForte1!"


def ensure_official_sectors() -> dict[str, Sector]:
    call_command("seed_setores", stdout=StringIO())
    return {s.codigo: s for s in Sector.objects.all()}


def create_user(
    *,
    matricula: str,
    nome: str,
    nivel_acesso: str,
    setor: Sector | None = None,
    senha: str = DEFAULT_PASSWORD,
    primeiro_acesso: bool = False,
    ativo: bool = True,
    pergunta: str | None = "Qual a cidade natal?",
    resposta: str | None = "Iracemápolis",
    funcao: str = "Servidor Público",
) -> Users:
    resposta_hash = None
    if pergunta and resposta:
        resposta_hash = bcrypt.hashpw(
            normalize_security_answer(resposta).encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")

    return Users.objects.create(
        matricula=matricula,
        nome=nome,
        funcao=funcao,
        nivel_acesso=nivel_acesso,
        id_setor=setor,
        senha_hash=bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
        primeiro_acesso=primeiro_acesso,
        pergunta_seguranca=pergunta if not primeiro_acesso else None,
        resposta_seguranca_hash=resposta_hash if not primeiro_acesso else None,
        ativo=ativo,
    )


def create_all_role_matrix_users() -> dict[str, Users]:
    """Cria os 9 usuários representativos exigidos pela Seção 43."""
    sectors = ensure_official_sectors()
    return {
        "secretario": create_user(
            matricula="SEC-001",
            nome="Secretário Geral",
            nivel_acesso=NivelAcesso.SECRETARIO,
            setor=None,
            funcao="Secretário Municipal",
        ),
        "gestor_bp": create_user(
            matricula="GES-BP-01",
            nome="Gestor Banco do Povo",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=sectors["BP"],
        ),
        "gestor_pat": create_user(
            matricula="GES-PAT-01",
            nome="Gestor PAT",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=sectors["PAT"],
        ),
        "gestor_sebrae": create_user(
            matricula="GES-SEB-01",
            nome="Gestor SEBRAE",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=sectors["SEBRAE"],
        ),
        "gestor_procon": create_user(
            matricula="GES-PRO-01",
            nome="Gestor PROCON",
            nivel_acesso=NivelAcesso.GESTOR,
            setor=sectors["PROCON"],
        ),
        "colab_bp": create_user(
            matricula="COL-BP-01",
            nome="Colaborador Banco do Povo",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=sectors["BP"],
        ),
        "colab_pat": create_user(
            matricula="COL-PAT-01",
            nome="Colaborador PAT",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=sectors["PAT"],
        ),
        "colab_sebrae": create_user(
            matricula="COL-SEB-01",
            nome="Colaborador SEBRAE",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=sectors["SEBRAE"],
        ),
        "colab_procon": create_user(
            matricula="COL-PRO-01",
            nome="Colaborador PROCON",
            nivel_acesso=NivelAcesso.COLABORADOR,
            setor=sectors["PROCON"],
        ),
    }
