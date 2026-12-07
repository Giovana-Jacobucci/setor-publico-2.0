"""Gerador multiplataforma de PDF pesquisável e vetorial usando ReportLab."""

from __future__ import annotations

import io
from typing import Any

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from reports.builders import ReportDocumentModel


_PRIMARY = colors.HexColor("#0F3A63")
_ACCENT = colors.HexColor("#F4B233")
_LIGHT_BG = colors.HexColor("#F4F7FA")
_BORDER = colors.HexColor("#CBD5E1")
_PALETTE = [
    colors.HexColor("#0F3A63"),
    colors.HexColor("#0C776B"),
    colors.HexColor("#F4B233"),
    colors.HexColor("#2563EB"),
    colors.HexColor("#64748B"),
    colors.HexColor("#D97706"),
    colors.HexColor("#059669"),
    colors.HexColor("#4F46E5"),
]


class ReportLabPdfGenerator:
    """Renderiza ReportDocumentModel em bytes PDF válidos com gráficos vetoriais e tabelas paginadas."""

    def render(self, doc_model: ReportDocumentModel) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=1.6 * cm,
            rightMargin=1.6 * cm,
            topMargin=1.8 * cm,
            bottomMargin=1.8 * cm,
            title=doc_model.title or "Relatório SIGDEI",
            author="SIGDEI — Prefeitura Municipal de Iracemápolis/SP",
        )

        styles = getSampleStyleSheet()
        style_org = ParagraphStyle(
            "SigdeiOrg",
            parent=styles["Normal"],
            fontSize=9,
            textColor=_PRIMARY,
            fontName="Helvetica-Bold",
        )
        style_title = ParagraphStyle(
            "SigdeiTitle",
            parent=styles["Heading1"],
            fontSize=15,
            leading=19,
            textColor=_PRIMARY,
            spaceAfter=4,
        )
        style_sub = ParagraphStyle(
            "SigdeiSub",
            parent=styles["Normal"],
            fontSize=9.5,
            textColor=colors.HexColor("#475569"),
            spaceAfter=8,
        )
        style_h2 = ParagraphStyle(
            "SigdeiH2",
            parent=styles["Heading2"],
            fontSize=11.5,
            textColor=_PRIMARY,
            spaceBefore=10,
            spaceAfter=6,
        )
        style_cell = ParagraphStyle(
            "SigdeiCell",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=11,
        )
        style_cell_bold = ParagraphStyle(
            "SigdeiCellBold",
            parent=style_cell,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )

        story: list[Any] = [
            Paragraph(doc_model.header_org, style_org),
            Paragraph(doc_model.header_system, style_sub),
            Paragraph(doc_model.title, style_title),
            Paragraph(doc_model.subtitle, style_sub),
            Paragraph(
                f"<b>{doc_model.period_label}</b> &nbsp;|&nbsp; "
                f"Emissão: {doc_model.generated_at.strftime('%d/%m/%Y %H:%M') if doc_model.generated_at else ''} &nbsp;|&nbsp; "
                f"Responsável: {doc_model.generated_by}",
                style_cell,
            ),
            Spacer(1, 10),
        ]

        # Tabelas detalhadas com repeatRows=1
        for table_spec in doc_model.tables:
            story.append(Paragraph(table_spec["titulo"], style_h2))
            headers = [Paragraph(str(h), style_cell_bold) for h in table_spec["headers"]]
            body_rows = [
                [Paragraph(str(cell), style_cell) for cell in row]
                for row in table_spec["rows"]
            ]
            if not body_rows:
                body_rows = [[Paragraph("Sem registros no período.", style_cell)] + [""] * (len(headers) - 1)]

            col_count = len(headers)
            avail_width = A4[0] - 3.2 * cm
            col_widths = [avail_width / col_count] * col_count
            if col_count == 5:
                col_widths = [2.0 * cm, 4.8 * cm, 3.3 * cm, 2.5 * cm, avail_width - 12.6 * cm]

            tbl = Table([headers] + body_rows, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), _PRIMARY),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                        ("GRID", (0, 0), (-1, -1), 0.5, _BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(tbl)
            story.append(Spacer(1, 10))

        # Gráficos vetoriais nativos
        for chart_spec in doc_model.charts[:4]:
            labels = chart_spec.get("labels") or []
            values = chart_spec.get("values") or []
            if not labels or not values or all(v == 0 for v in values):
                continue
            story.append(Paragraph(chart_spec["titulo"], style_h2))
            story.append(self._build_chart_drawing(chart_spec["tipo"], labels, values))
            story.append(Spacer(1, 8))

        # Fontes e notas
        if doc_model.sources:
            story.append(Paragraph("Fontes Oficiais Consultadas", style_h2))
            story.append(Paragraph(", ".join(doc_model.sources), style_cell))
        for note in doc_model.footer_notes:
            story.append(Spacer(1, 4))
            story.append(Paragraph(f"• {note}", style_cell))

        def _draw_footer(canvas, _doc):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#64748B"))
            canvas.drawString(1.6 * cm, 1.0 * cm, "SIGDEI — Departamento de Desenvolvimento Econômico de Iracemápolis/SP")
            canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f"Página {canvas.getPageNumber()}")
            canvas.restoreState()

        doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
        return buffer.getvalue()

    @staticmethod
    def _build_chart_drawing(chart_type: str, labels: list[str], values: list[float]) -> Drawing:
        drawing = Drawing(450, 175)
        if chart_type == "doughnut" and all(v >= 0 for v in values) and sum(values) > 0:
            pie = Pie()
            pie.x = 60
            pie.y = 20
            pie.width = 120
            pie.height = 120
            pie.data = values
            pie.labels = [f"{lbl} ({val:.1f}%)" for lbl, val in zip(labels, values)]
            for idx in range(len(values)):
                pie.slices[idx].fillColor = _PALETTE[idx % len(_PALETTE)]
            drawing.add(pie)
            return drawing

        bc = VerticalBarChart()
        bc.x = 45
        bc.y = 30
        bc.height = 125
        bc.width = 380
        bc.data = [values]
        bc.bars[0].fillColor = _PRIMARY
        bc.valueAxis.valueMin = 0
        bc.categoryAxis.categoryNames = labels
        bc.categoryAxis.labels.boxAnchor = "ne"
        bc.categoryAxis.labels.angle = 15
        bc.categoryAxis.labels.fontSize = 7.5
        drawing.add(bc)
        return drawing
