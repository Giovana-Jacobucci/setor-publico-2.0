"""Popula de forma idempotente os domínios auxiliares oficiais (Ocupações CBO — PT03)."""

from django.core.management.base import BaseCommand
from django.db import transaction

from sector.domain.catalog_definitions import (
    OFFICIAL_CBO_LIST,
    OFFICIAL_DESFECHOS,
    OFFICIAL_RAMOS_ATIVIDADE,
)
from sector.models import OcupacaoCBO


class Command(BaseCommand):
    help = "Cadastra de forma idempotente a tabela simplificada de ocupações CBO e valida domínios fechados."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0
        official_codes = {item["codigo"] for item in OFFICIAL_CBO_LIST}

        with transaction.atomic():
            for spec in OFFICIAL_CBO_LIST:
                codigo = spec["codigo"]
                defaults = {
                    "titulo": spec["titulo"],
                    "familia": spec["familia"],
                    "ativo": True,
                }
                obj, created = OcupacaoCBO.objects.get_or_create(
                    codigo=codigo,
                    defaults=defaults,
                )
                if created:
                    created_count += 1
                else:
                    changed = False
                    for attr, value in defaults.items():
                        if getattr(obj, attr) != value:
                            setattr(obj, attr, value)
                            changed = True
                    if changed:
                        obj.save()
                        updated_count += 1

            deactivated = OcupacaoCBO.objects.exclude(codigo__in=official_codes).filter(ativo=True).update(ativo=False)

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_dominios concluído: CBO ({created_count} criados, {updated_count} atualizados, "
                f"{deactivated} inativados); {len(OFFICIAL_RAMOS_ATIVIDADE)} ramos de atividade e "
                f"{len(OFFICIAL_DESFECHOS)} desfechos validados."
            )
        )
