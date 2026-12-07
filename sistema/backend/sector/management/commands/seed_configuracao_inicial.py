"""Popula de forma idempotente a configuração inicial de indicadores exibidos nos painéis setoriais (RF11, RF12)."""

from django.core.management.base import BaseCommand
from django.db import transaction

from sector.domain.indicator_contracts import EscopoIndicador
from sector.models import ConfiguracaoIndicadorSetor, Indicador, Sector


class Command(BaseCommand):
    help = (
        "Cria a configuração padrão de apresentação dos indicadores setoriais (BP, PAT e SEBRAE), "
        "preservando personalizações já feitas por gestores ou pelo Secretário."
    )

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        with transaction.atomic():
            sectors = Sector.objects.filter(ativo=True, possui_indicadores_proprios=True).order_by("codigo")
            for sector in sectors:
                indicators = Indicador.objects.filter(
                    id_setor=sector,
                    escopo=EscopoIndicador.SETORIAL,
                    ativo=True,
                ).order_by("codigo")
                for idx, indicator in enumerate(indicators, start=1):
                    _, created = ConfiguracaoIndicadorSetor.objects.get_or_create(
                        setor=sector,
                        indicador=indicator,
                        defaults={"exibir": True, "ordem": idx},
                    )
                    if created:
                        created_count += 1
                    else:
                        existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_configuracao_inicial concluído: {created_count} vínculos criados, "
                f"{existing_count} configurações existentes preservadas."
            )
        )
