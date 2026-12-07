"""Builder concreto para Relatório Estratégico de Impacto Cruzado (RF33)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .base import ReportDocumentModel


class CrossIndicatorsReportBuilder:
    """Constrói o relatório estratégico IC-01 a IC-04 + trilhas autorizadas (sem PROCON)."""

    def __init__(
        self,
        *,
        cross_data: dict[str, Any],
        trails_data: dict[str, Any] | None,
        generated_by: str,
        generated_at: datetime,
    ) -> None:
        self.cross_data = cross_data
        self.trails_data = trails_data or {}
        self.generated_by = generated_by
        self.generated_at = generated_at
        self._doc = ReportDocumentModel()

    def reset(self) -> None:
        self._doc = ReportDocumentModel()

    def build_header(self) -> None:
        self._doc.generated_at = self.generated_at
        self._doc.generated_by = self.generated_by

    def build_title(self) -> None:
        self._doc.title = "Relatório de Impacto Cruzado entre Setores de Fomento"
        self._doc.subtitle = "Escopo: SEBRAE Aqui · Banco do Povo · PAT (PROCON excluído conforme RN28)"

    def build_period(self) -> None:
        per = self.cross_data.get("periodo", {})
        self._doc.period_label = f"Período de referência: {per.get('inicio', '')} a {per.get('fim', '')}"

    def build_summary(self) -> None:
        self._doc.summary_cards = [
            {
                "codigo": ind["codigo"],
                "nome": ind["nome"],
                "valor": ind.get("valor"),
                "unidade": ind.get("unidade", ""),
                "status": ind.get("status", ""),
            }
            for ind in self.cross_data.get("indicadores", [])
        ]

    def build_indicators(self) -> None:
        self._doc.indicators = list(self.cross_data.get("indicadores", []))

    def build_charts(self) -> None:
        indicadores = self.cross_data.get("indicadores", [])
        pct_items = [i for i in indicadores if i.get("tipo_dado") == "porcentagem" and i.get("valor") is not None]
        if pct_items:
            self._doc.charts.append(
                {
                    "codigo": "IC-PCT",
                    "titulo": "Indicadores Percentuais de Impacto Cruzado (%)",
                    "tipo": "bar",
                    "unidade": "%",
                    "labels": [i["codigo"] for i in pct_items],
                    "values": [float(i["valor"]) for i in pct_items],
                }
            )

    def build_tables(self) -> None:
        rows = []
        for ind in self.cross_data.get("indicadores", []):
            val = ind.get("valor") if ind.get("valor") is not None else "—"
            num = ind.get("numerador") if ind.get("numerador") is not None else "—"
            den = ind.get("denominador") if ind.get("denominador") is not None else "—"
            rows.append(
                [
                    ind.get("codigo", ""),
                    ind.get("nome", ""),
                    f"{val} {ind.get('unidade', '')}".strip(),
                    f"Num: {num} | Den: {den}",
                    ind.get("status", ""),
                ]
            )
        self._doc.tables.append(
            {
                "titulo": "Indicadores Cruzados Oficiais (IC-01 a IC-04)",
                "headers": ["Código", "Indicador", "Resultado", "Composição", "Status"],
                "rows": rows,
            }
        )

        trilhas = self.trails_data.get("trilhas", [])
        if trilhas:
            trail_rows = [
                [
                    str(t.get("razao_social", "")),
                    " → ".join(t.get("setores", [])),
                    str(len(t.get("eventos", []))),
                ]
                for t in trilhas[:30]
            ]
            self._doc.tables.append(
                {
                    "titulo": "Trilhas Autorizadas de Empresas Multissetoriais (RF34)",
                    "headers": ["Empresa", "Setores de Fomento", "Eventos no Período"],
                    "rows": trail_rows,
                }
            )

    def build_sources(self) -> None:
        self._doc.sources = ["vw_ind_fomento_eventos"]

    def build_footer(self) -> None:
        self._doc.footer_notes = [
            "IC-02 demonstra associação temporal (PT10 > BP08), não comprovação isolada de causalidade.",
            "Registros do PROCON são excluídos na origem (RN28 / RNF17).",
        ]

    def build(self) -> ReportDocumentModel:
        return self._doc
