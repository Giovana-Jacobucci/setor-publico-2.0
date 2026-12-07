"""Cria o primeiro Secretário do SIGDEI em uma instalação PostgreSQL vazia (Seção 35)."""

from __future__ import annotations

from getpass import getpass

import bcrypt
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.exceptions import ValidationError

from users.models import NivelAcesso, Users
from users.validators import normalize_matricula, validar_senha


class Command(BaseCommand):
    help = "Cria o primeiro Secretário do SIGDEI de forma interativa e segura no PostgreSQL."

    def add_arguments(self, parser):
        parser.add_argument("--matricula", help="Matrícula do Secretário inicial")
        parser.add_argument("--nome", help="Nome completo do Secretário inicial")
        parser.add_argument("--funcao", help="Função/cargo do Secretário inicial")

    def handle(self, *args, **options):
        if Users.objects.exists():
            raise CommandError("Já existem usuários cadastrados. Utilize o gerenciamento oficial do SIGDEI.")

        matricula = normalize_matricula(options.get("matricula") or input("Matrícula: "))
        nome = (options.get("nome") or input("Nome completo: ")).strip()
        funcao = (
            options.get("funcao")
            or input("Função [Secretário do Departamento de Desenvolvimento Econômico]: ").strip()
            or "Secretário do Departamento de Desenvolvimento Econômico"
        )
        if not matricula or not nome:
            raise CommandError("Matrícula e nome são obrigatórios.")

        password = getpass("Senha inicial: ")
        confirmation = getpass("Confirme a senha inicial: ")
        if password != confirmation:
            raise CommandError("As senhas não coincidem.")
        try:
            validar_senha(password)
        except ValidationError as exc:
            raise CommandError(str(exc.detail if hasattr(exc, "detail") else exc)) from exc

        with transaction.atomic():
            if Users.objects.exists():
                raise CommandError("Já existem usuários cadastrados. Operação interrompida.")
            Users.objects.create(
                matricula=matricula,
                nome=nome,
                funcao=funcao,
                senha_hash=bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
                nivel_acesso=NivelAcesso.SECRETARIO,
                primeiro_acesso=True,
                ativo=True,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Secretário inicial '{nome}' ({matricula}) criado com sucesso. "
                "Conclua o primeiro acesso ao entrar no sistema."
            )
        )
