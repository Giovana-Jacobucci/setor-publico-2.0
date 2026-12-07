"""Serviço de histórico compartilhado de empresas e avisos de atendimentos anteriores (RF31, RF41, RN22, RNF17)."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from sector.models import Atendimento, CodigoSetor, Empresa, ValorCampoAtendimento
from users.models import Users
from users.policies import can_access_procon_records


class CompanyHistoryService:
    """Projeta linha do tempo compartilhada sem vazar campos específicos alheios ou registros do PROCON."""

    _SUMMARY_FIELD_BY_SECTOR = {
        CodigoSetor.BP: "BP01",
        CodigoSetor.PAT: "PT01",
        CodigoSetor.SEBRAE: "SB01",
        CodigoSetor.PROCON: "PC01",
    }

    def get_authorized_queryset(self, *, user: Users, empresa: Empresa) -> QuerySet[Atendimento]:
        qs = (
            Atendimento.objects.filter(empresa=empresa)
            .select_related("setor")
            .order_by("-data_atendimento", "-id")
        )
        if not can_access_procon_records(user):
            qs = qs.exclude(setor__codigo=CodigoSetor.PROCON)
        return qs

    def get_authorized_sectors_summary(
        self,
        *,
        user: Users,
        empresa: Empresa,
        exclude_sector_codigo: str | None = None,
    ) -> list[dict[str, str]]:
        qs = self.get_authorized_queryset(user=user, empresa=empresa)
        if exclude_sector_codigo:
            qs = qs.exclude(setor__codigo=exclude_sector_codigo)
        rows = qs.values_list("setor__codigo", "setor__nome").distinct()
        return sorted(
            ({"codigo": codigo, "nome": nome} for codigo, nome in rows),
            key=lambda item: item["nome"],
        )

    def build_previous_warning(
        self,
        *,
        user: Users,
        empresa: Empresa,
    ) -> str | None:
        user_sector_code = getattr(getattr(user, "id_setor", None), "codigo", None)
        other_sectors = self.get_authorized_sectors_summary(
            user=user,
            empresa=empresa,
            exclude_sector_codigo=user_sector_code,
        )
        if not other_sectors:
            return None
        names = [item["nome"] for item in other_sectors]
        if len(names) == 1:
            joined = names[0]
        else:
            joined = ", ".join(names[:-1]) + f" e {names[-1]}"
        return f"Esta empresa já possui atendimentos registrados nos setores: {joined}."

    def serialize_history_items(
        self,
        *,
        user: Users,
        atendimentos: list[Atendimento],
    ) -> list[dict[str, Any]]:
        if not atendimentos:
            return []

        atendimento_ids = [a.pk for a in atendimentos]
        summary_codes = set(self._SUMMARY_FIELD_BY_SECTOR.values())
        valores = (
            ValorCampoAtendimento.objects.filter(
                atendimento_id__in=atendimento_ids,
                campo__codigo__in=summary_codes,
            )
            .select_related("campo")
            .values("atendimento_id", "campo__codigo", "valor_texto")
        )
        tipo_by_atendimento: dict[int, str] = {}
        for row in valores:
            if row["valor_texto"]:
                tipo_by_atendimento[row["atendimento_id"]] = row["valor_texto"]

        items: list[dict[str, Any]] = []
        for atendimento in atendimentos:
            # Garantia extra contra vazamento acidental em memória
            if atendimento.setor.codigo == CodigoSetor.PROCON and not can_access_procon_records(user):
                continue
            items.append(
                {
                    "id": atendimento.pk,
                    "data_atendimento": atendimento.data_atendimento.isoformat(),
                    "setor_codigo": atendimento.setor.codigo,
                    "setor_nome": atendimento.setor.nome,
                    "tipo_atendimento": tipo_by_atendimento.get(atendimento.pk) or "Atendimento registrado",
                    "desfecho": atendimento.desfecho,
                }
            )
        return items
