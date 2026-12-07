"""Popula de forma idempotente as definições oficiais dos campos específicos por setor (RF39)."""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sector.domain.catalog_definitions import OFFICIAL_SECTOR_FIELDS
from sector.models import CampoSetor, Sector


class Command(BaseCommand):
    help = "Popula de forma idempotente os campos específicos oficiais de BP, PAT, SEBRAE e PROCON."

    def handle(self, *args, **options):
        sectors_by_code = {s.codigo: s for s in Sector.objects.all()}
        required_sectors = {item["setor"] for item in OFFICIAL_SECTOR_FIELDS}
        missing = sorted(required_sectors - set(sectors_by_code.keys()))
        if missing:
            raise CommandError(
                f"Setores ausentes ({', '.join(missing)}). Execute 'seed_setores' antes de 'seed_campos_setoriais'."
            )

        created_count = 0
        updated_count = 0
        active_pairs: set[tuple[int, str]] = set()

        with transaction.atomic():
            for spec in OFFICIAL_SECTOR_FIELDS:
                sector = sectors_by_code[spec["setor"]]
                codigo = spec["codigo"]
                active_pairs.add((sector.id_setor, codigo))
                defaults = {
                    "nome": spec["nome"],
                    "tipo_dado": spec["tipo_dado"],
                    "obrigatorio": spec["obrigatorio"],
                    "automatico": spec["automatico"],
                    "dominio_valores": spec["dominio_valores"],
                    "condicao_obrigatoria": spec["condicao_obrigatoria"],
                    "validacao": spec["validacao"],
                    "ordem": spec["ordem"],
                    "ativo": True,
                }
                campo, created = CampoSetor.objects.get_or_create(
                    setor=sector,
                    codigo=codigo,
                    defaults=defaults,
                )
                if created:
                    created_count += 1
                else:
                    changed = False
                    for attr, value in defaults.items():
                        if getattr(campo, attr) != value:
                            setattr(campo, attr, value)
                            changed = True
                    if changed:
                        campo.save()
                        updated_count += 1

            deactivated_count = 0
            for existing in CampoSetor.objects.filter(ativo=True):
                if (existing.setor_id, existing.codigo) not in active_pairs:
                    existing.ativo = False
                    existing.save(update_fields=["ativo"])
                    deactivated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_campos_setoriais concluído: {created_count} criados, "
                f"{updated_count} atualizados, {deactivated_count} obsoletos inativados."
            )
        )
