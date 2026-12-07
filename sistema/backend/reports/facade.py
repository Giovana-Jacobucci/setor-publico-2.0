"""Façade (GoF Façade) e Decorator para geração segura e consistente de relatórios PDF."""

from __future__ import annotations

from functools import wraps
import hashlib
import json
import logging
import time
from typing import Any

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from reports.builders import CrossIndicatorsReportBuilder, ReportDirector, SectorReportBuilder
from reports.generators import ReportLabPdfGenerator
from sector.indicators import IndicatorFacade
from users.models import Users
from users.policies import can_access_cross_indicators
from users.services.audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger


logger = logging.getLogger("sigdei.reports")


def measure_report_generation(report_kind: str):
    """Decorator GoF para telemetria de geração de relatório sem expor conteúdo sensível."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.info("report=%s elapsed_ms=%s", report_kind, elapsed_ms)

        return wrapper

    return decorator


class ReportFacade:
    """Coordena autorização, fonte única (IndicatorFacade), Builder e geração PDF em memória."""

    def __init__(
        self,
        *,
        indicator_facade: IndicatorFacade | None = None,
        pdf_generator: ReportLabPdfGenerator | None = None,
        audit_logger: SecurityAuditLogger | None = None,
    ) -> None:
        self.indicator_facade = indicator_facade or IndicatorFacade()
        self.pdf_generator = pdf_generator or ReportLabPdfGenerator()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()

    @staticmethod
    def compute_snapshot_hash(payload: dict[str, Any]) -> str:
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()[:16]

    @measure_report_generation("sector_json")
    def get_sector_report_data(
        self,
        *,
        user: Users,
        setor_codigo: str | None,
        data_inicio: str | None,
        data_fim: str | None,
        apenas_configurados: bool = True,
    ) -> dict[str, Any]:
        data = self.indicator_facade.get_sector_indicators(
            user=user,
            setor_codigo=setor_codigo,
            data_inicio=data_inicio,
            data_fim=data_fim,
            apenas_configurados=apenas_configurados,
        )
        data["snapshot_hash"] = self.compute_snapshot_hash(data)
        return data

    @measure_report_generation("sector_pdf")
    def generate_sector_pdf(
        self,
        *,
        user: Users,
        setor_codigo: str | None,
        data_inicio: str | None,
        data_fim: str | None,
        apenas_configurados: bool = True,
        ip_origem: str | None = None,
    ) -> tuple[bytes, str, str]:
        data = self.get_sector_report_data(
            user=user,
            setor_codigo=setor_codigo,
            data_inicio=data_inicio,
            data_fim=data_fim,
            apenas_configurados=apenas_configurados,
        )
        builder = SectorReportBuilder(
            sector_data=data,
            generated_by=f"{user.nome} ({user.matricula})",
            generated_at=timezone.localtime(),
        )
        doc_model = ReportDirector.construct(builder)
        pdf_bytes = self.pdf_generator.render(doc_model)

        setor_slug = data["setor"]["nome"].replace(" ", "_")
        per = data["periodo"]
        filename = f"SIGDEI_{setor_slug}_{per['inicio']}_a_{per['fim']}.pdf"

        self.audit_logger.log_event(
            tipo_operacao="EXPORTACAO_RELATORIO_SETORIAL",
            status="SUCESSO",
            usuario_responsavel=user,
            matricula_referencia=user.matricula,
            ip_origem=ip_origem,
            metadados={"setor": data["setor"]["codigo"], "periodo": per, "snapshot": data["snapshot_hash"]},
        )
        return pdf_bytes, filename, data["snapshot_hash"]

    @measure_report_generation("cross_json")
    def get_cross_report_data(
        self,
        *,
        user: Users,
        data_inicio: str | None,
        data_fim: str | None,
    ) -> dict[str, Any]:
        if not can_access_cross_indicators(user):
            raise PermissionDenied("Relatório de impacto cruzado é restrito a Secretário e Gestores.")
        cross = self.indicator_facade.get_cross_indicators(
            user=user,
            data_inicio=data_inicio,
            data_fim=data_fim,
        )
        trails = self.indicator_facade.get_cross_trails(
            user=user,
            codigo="IC-04",
            data_inicio=data_inicio,
            data_fim=data_fim,
        )
        combined = {"cruzados": cross, "trilhas": trails}
        combined["snapshot_hash"] = self.compute_snapshot_hash(cross)
        return combined

    @measure_report_generation("cross_pdf")
    def generate_cross_pdf(
        self,
        *,
        user: Users,
        data_inicio: str | None,
        data_fim: str | None,
        ip_origem: str | None = None,
    ) -> tuple[bytes, str, str]:
        combined = self.get_cross_report_data(
            user=user,
            data_inicio=data_inicio,
            data_fim=data_fim,
        )
        builder = CrossIndicatorsReportBuilder(
            cross_data=combined["cruzados"],
            trails_data=combined["trilhas"],
            generated_by=f"{user.nome} ({user.matricula})",
            generated_at=timezone.localtime(),
        )
        doc_model = ReportDirector.construct(builder)
        pdf_bytes = self.pdf_generator.render(doc_model)

        per = combined["cruzados"]["periodo"]
        filename = f"SIGDEI_Impacto_Cruzado_{per['inicio']}_a_{per['fim']}.pdf"

        self.audit_logger.log_event(
            tipo_operacao="EXPORTACAO_RELATORIO_CRUZADO",
            status="SUCESSO",
            usuario_responsavel=user,
            matricula_referencia=user.matricula,
            ip_origem=ip_origem,
            metadados={"periodo": per, "snapshot": combined["snapshot_hash"]},
        )
        return pdf_bytes, filename, combined["snapshot_hash"]
