"""Contrato Builder (GoF Builder) para relatórios institucionais SIGDEI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass
class ReportDocumentModel:
    """Estrutura intermediária montada passo a passo pelo Builder antes da renderização PDF."""

    header_org: str = "Prefeitura Municipal de Iracemápolis/SP — Departamento de Desenvolvimento Econômico"
    header_system: str = "SIGDEI — Sistema de Gestão Integrada"
    title: str = ""
    subtitle: str = ""
    period_label: str = ""
    generated_at: datetime | None = None
    generated_by: str = ""
    summary_cards: list[dict[str, Any]] = field(default_factory=list)
    indicators: list[dict[str, Any]] = field(default_factory=list)
    charts: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    footer_notes: list[str] = field(default_factory=list)


class ReportBuilder(Protocol):
    """Contrato Builder (GoF) para construção padronizada de relatórios."""

    def reset(self) -> None: ...
    def build_header(self) -> None: ...
    def build_title(self) -> None: ...
    def build_period(self) -> None: ...
    def build_summary(self) -> None: ...
    def build_indicators(self) -> None: ...
    def build_charts(self) -> None: ...
    def build_tables(self) -> None: ...
    def build_sources(self) -> None: ...
    def build_footer(self) -> None: ...
    def build(self) -> ReportDocumentModel: ...


class ReportDirector:
    """Orquestra a sequência fixa de montagem compartilhada entre relatórios setoriais e cruzados."""

    @staticmethod
    def construct(builder: ReportBuilder) -> ReportDocumentModel:
        builder.reset()
        builder.build_header()
        builder.build_title()
        builder.build_period()
        builder.build_summary()
        builder.build_indicators()
        builder.build_charts()
        builder.build_tables()
        builder.build_sources()
        builder.build_footer()
        return builder.build()
