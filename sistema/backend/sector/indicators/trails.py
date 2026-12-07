"""Detalhamento seguro das trilhas multissetoriais de fomento (RF34, RNF17, RN22, RN28)."""

from __future__ import annotations

from datetime import date
from typing import Any

from .queries import PostgresIndicatorQueryPort


class CrossIndicatorTrailService:
    """Recupera trilhas cronológicas de empresas em fomento (nunca expõe PROCON nem campos específicos alheios)."""

    def __init__(self, query_port: PostgresIndicatorQueryPort | None = None) -> None:
        self.query_port = query_port or PostgresIndicatorQueryPort()

    def get_trails(
        self,
        *,
        codigo: str,
        data_inicio: date,
        data_fim: date,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        # Usa exclusivamente vw_ind_fomento_eventos (já exclui PROCON na origem)
        rows = self.query_port.fetch_grouped_metrics(
            """
            SELECT
                id_empresa,
                razao_social,
                setor_codigo,
                setor_nome,
                data_atendimento,
                data_liberacao,
                data_abertura_vaga,
                tipo_evento,
                tipo_resumo,
                desfecho
            FROM vw_ind_fomento_eventos
            WHERE data_atendimento BETWEEN %s AND %s
            ORDER BY id_empresa ASC, data_atendimento ASC, id_atendimento ASC
            """,
            [data_inicio, data_fim],
        )

        by_company: dict[int, dict[str, Any]] = {}
        for row in rows:
            emp_id = int(row["id_empresa"])
            bucket = by_company.setdefault(
                emp_id,
                {
                    "id_empresa": emp_id,
                    "razao_social": row["razao_social"],
                    "setores": [],
                    "eventos": [],
                },
            )
            if row["setor_codigo"] not in bucket["setores"]:
                bucket["setores"].append(row["setor_codigo"])
            bucket["eventos"].append(
                {
                    "setor_codigo": row["setor_codigo"],
                    "setor_nome": row["setor_nome"],
                    "data_atendimento": row["data_atendimento"].isoformat(),
                    "tipo_atendimento": row["tipo_resumo"],
                    "desfecho": row["desfecho"],
                }
            )

        trails = list(by_company.values())
        if codigo == "IC-04":
            trails = [t for t in trails if len(t["setores"]) >= 2]
        elif codigo == "IC-03":
            trails = [t for t in trails if set(t["setores"]) >= {"SEBRAE", "BP", "PAT"}]
        elif codigo == "IC-01":
            trails = [t for t in trails if set(t["setores"]) >= {"SEBRAE", "BP"}]
        elif codigo == "IC-02":
            trails = [t for t in trails if set(t["setores"]) >= {"BP", "PAT"}]

        return trails[:limit]
