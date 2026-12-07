# Relatórios Oficiais e Exportação PDF — SIGDEI (Parte 6)

## 1. Arquitetura e Padrões GoF (`sistema/backend/reports/`)
- **Biblioteca PDF:** **ReportLab** (`reportlab 5.1.0`, Python puro multiplataforma Windows/Linux, sem dependência de GTK/Cairo), gerando PDFs em memória (`io.BytesIO()`) com texto pesquisável, acentuação UTF-8, tabelas com cabeçalhos repetidos (`repeatRows=1`), numeração de páginas e gráficos vetoriais nativos (`VerticalBarChart`, `Pie`).
- **Builder + Director (`reports/builders/`):** `ReportDirector` orquestra `SectorReportBuilder` (`RF15`) e `CrossIndicatorsReportBuilder` (`RF33`) sobre `ReportDocumentModel`.
- **Façade + Decorator (`reports/facade.py`):** `ReportFacade` com `@measure_report_generation` valida autorização, consome exclusivamente `IndicatorFacade` (Fonte Única de Verdade), gera `snapshot_hash` SHA-256 para consistência Dashboard ↔ PDF e registra auditoria em `AuditoriaSeguranca`.

## 2. Endpoints e Segurança
- `GET /api/v1/relatorios/setorial/` e `GET /api/v1/relatorios/setorial/pdf/`
- `GET /api/v1/relatorios/impacto-cruzado/` e `GET /api/v1/relatorios/impacto-cruzado/pdf/` (restritos a `Secretário` e `Gestor`; `403` para `Colaborador`; sem dados do `PROCON`).
