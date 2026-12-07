"""Criação das Views SQL tipadas no PostgreSQL para indicadores setoriais e cruzados (Parte 5)."""

from pathlib import Path
from django.db import migrations


_VIEWS_DIR = Path(__file__).resolve().parent.parent / "sql" / "views"


def _read_sql(filename: str) -> str:
    return (_VIEWS_DIR / filename).read_text(encoding="utf-8")


def _mark_implemented_indicators(apps, schema_editor):
    Indicador = apps.get_model("sector", "Indicador")
    # PT-I5 permanece com view_implementada=True na camada SQL, porém com status NAO_CALCULAVEL
    # caso não haja registro com PT10 e PT11 simultâneos (PEND-07).
    Indicador.objects.filter(ativo=True).update(view_implementada=True)


def _unmark_implemented_indicators(apps, schema_editor):
    Indicador = apps.get_model("sector", "Indicador")
    Indicador.objects.all().update(view_implementada=False)


class Migration(migrations.Migration):
    dependencies = [
        ("sector", "0007_atendimento_idempotencia"),
    ]

    operations = [
        migrations.RunSQL(
            sql=_read_sql("banco_povo.sql"),
            reverse_sql="DROP VIEW IF EXISTS vw_ind_bp_base;",
        ),
        migrations.RunSQL(
            sql=_read_sql("pat.sql"),
            reverse_sql="DROP VIEW IF EXISTS vw_ind_pat_base;",
        ),
        migrations.RunSQL(
            sql=_read_sql("sebrae.sql"),
            reverse_sql="DROP VIEW IF EXISTS vw_ind_sebrae_base;",
        ),
        migrations.RunSQL(
            sql=_read_sql("cross_indicators.sql"),
            reverse_sql="DROP VIEW IF EXISTS vw_ind_fomento_eventos;",
        ),
        migrations.RunPython(_mark_implemented_indicators, _unmark_implemented_indicators),
    ]
