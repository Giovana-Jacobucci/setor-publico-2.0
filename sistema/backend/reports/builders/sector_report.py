"""Builder concreto para Relatórios Setoriais (RF15)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .base import ReportDocumentModel


class SectorReportBuilder:
    """Constrói o modelo estruturado de relatório setorial a partir de dados oficiais da IndicatorFacade."""

    def __init__(
        self,
        *,
        sector_data: dict[str, Any],
        generated_by: str,
        generated_at: datetime,
    ) -> None:
        self.sector_data = sector_data
        self.generated_by = generated_by
        self.generated_at = generated_at
        self._doc = ReportDocumentModel()

    def reset(self) -> None:
        self._doc = ReportDocumentModel()

    def build_header(self) -> None:
        self._doc.generated_at = self.generated_at
        self._doc.generated_by = self.generated_by

    def build_title(self) -> None:
        setor = self.sector_data.get("setor", {})
        self._doc.title = f"Relatório Setorial de Indicadores — {setor.get('nome', '')}"
        self._doc.subtitle = f"Setor: {setor.get('codigo', '')} · Fonte Única de Verdade (PostgreSQL)"

    def build_period(self) -> None:
        per = self.sector_data.get("periodo", {})
        self._doc.period_label = f"Período de referência: {per.get('inicio', '')} a {per.get('fim', '')}"

    def build_summary(self) -> None:
        indicadores = self.sector_data.get("indicadores", [])
        self._doc.summary_cards = [
            {
                "codigo": ind["codigo"],
                "nome": ind["nome"],
                "valor": ind.get("valor"),
                "unidade": ind.get("unidade", ""),
                "status": ind.get("status", ""),
            }
            for ind in indicadores
        ]

    def build_indicators(self) -> None:
        self._doc.indicators = list(self.sector_data.get("indicadores", []))

    def build_charts(self) -> None:
        for ind in self.sector_data.get("indicadores", []):
            grupos = ind.get("grupos") or []
            if grupos:
                self._doc.charts.append(
                    {
                        "codigo": ind["codigo"],
                        "titulo": f"{ind['codigo']} — {ind['nome']}",
                        "tipo": ind.get("grafico", "bar"),
                        "unidade": ind.get("unidade", ""),
                        "labels": [str(g.get("categoria", ""))[:22] for g in grupos[:8]],
                        "values": [float(g.get("valor") or 0) for g in grupos[:8]],
                    }
                )

    def build_tables(self) -> None:
        rows = []
        for ind in self.sector_data.get("indicadores", []):
            val_display = ind.get("valor") if ind.get("valor") is not None else "—"
            obs = ind.get("motivo_status") or ind.get("limitacao") or "Calculado automaticamente"
            rows.append(
                [
                    ind.get("codigo", ""),
                    ind.get("nome", ""),
                    f"{val_display} {ind.get('unidade', '')}".strip(),
                    ind.get("status", ""),
                    obs,
                ]
            )
        self._doc.tables.append(
            {
                "titulo": "Detalhamento Oficial dos Indicadores",
                "headers": ["Código", "Indicador", "Resultado", "Status", "Observação"],
                "rows": rows,
            }
        )

    def build_sources(self) -> None:
        fontes = sorted({str(ind.get("fonte", "")) for ind in self.sector_data.get("indicadores", []) if ind.get("fonte")})
        self._doc.sources = fontes

    def build_footer(self) -> None:
        self._doc.footer_notes = [
            "Documento gerado deterministicamente a partir das Views SQL oficiais do PostgreSQL (RF15 / RN24).",
        ]

    def build(self) -> ReportDocumentModel:
        return self._doc
