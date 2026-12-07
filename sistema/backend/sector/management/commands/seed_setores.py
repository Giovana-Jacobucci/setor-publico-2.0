"""Popula de forma idempotente exclusivamente os quatro setores oficiais do SIGDEI."""

from django.core.management.base import BaseCommand
from django.db import transaction

from sector.domain.catalog_definitions import OFFICIAL_SECTORS
from sector.models import Sector


class Command(BaseCommand):
    help = "Cadastra ou sincroniza de forma idempotente os 4 setores oficiais (BP, PAT, SEBRAE, PROCON)."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0
        official_codes = {item["codigo"] for item in OFFICIAL_SECTORS}

        with transaction.atomic():
            for spec in OFFICIAL_SECTORS:
                codigo = spec["codigo"]
                defaults = {k: v for k, v in spec.items() if k != "codigo"}
                sector, created = Sector.objects.get_or_create(
                    codigo=codigo,
                    defaults=defaults,
                )
                if created:
                    created_count += 1
                else:
                    changed = False
                    for attr, value in defaults.items():
                        if getattr(sector, attr) != value:
                            setattr(sector, attr, value)
                            changed = True
                    if changed:
                        sector.save()
                        updated_count += 1

            obsolete_qs = Sector.objects.exclude(codigo__in=official_codes).filter(ativo=True)
            deactivated_count = obsolete_qs.update(ativo=False)

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_setores concluído: {created_count} criados, "
                f"{updated_count} atualizados, {deactivated_count} obsoletos inativados."
            )
        )
