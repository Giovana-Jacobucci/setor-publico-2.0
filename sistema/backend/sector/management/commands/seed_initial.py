"""Comando central para execução ordenada e transacional dos seeds oficiais do SIGDEI (Seção 28)."""

from django.core.management import BaseCommand, call_command
from django.db import transaction


class Command(BaseCommand):
    help = (
        "Executa na ordem oficial e de forma idempotente: "
        "1) seed_setores -> 2) seed_dominios -> 3) seed_campos_setoriais -> "
        "4) seed_catalogo_indicadores -> 5) seed_configuracao_inicial."
    )

    def handle(self, *args, **options):
        steps = (
            "seed_setores",
            "seed_dominios",
            "seed_campos_setoriais",
            "seed_catalogo_indicadores",
            "seed_configuracao_inicial",
        )
        with transaction.atomic():
            for step in steps:
                call_command(step, stdout=self.stdout, stderr=self.stderr)

        self.stdout.write(self.style.SUCCESS("seed_initial executado integralmente com sucesso."))
