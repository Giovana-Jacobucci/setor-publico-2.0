from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.permissions import IsFirstAccessCompleted
from users.services.audit_service import extract_client_ip

from .facade import ReportFacade


class SectorReportDataView(APIView):
    """Dados estruturados oficiais do relatório setorial (mesma fonte do PDF)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        apenas_cfg = str(request.query_params.get("apenas_configurados") or "true").lower() in {"1", "true", "sim"}
        data = ReportFacade().get_sector_report_data(
            user=request.user,
            setor_codigo=request.query_params.get("setor"),
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            apenas_configurados=apenas_cfg,
        )
        return Response(data, status=status.HTTP_200_OK)


class SectorReportPdfView(APIView):
    """Exportação PDF oficial de relatório setorial (RF15)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        apenas_cfg = str(request.query_params.get("apenas_configurados") or "true").lower() in {"1", "true", "sim"}
        pdf_bytes, filename, snapshot_hash = ReportFacade().generate_sector_pdf(
            user=request.user,
            setor_codigo=request.query_params.get("setor"),
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            apenas_configurados=apenas_cfg,
            ip_origem=extract_client_ip(request),
        )
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["X-SIGDEI-Snapshot-Hash"] = snapshot_hash
        response["Access-Control-Expose-Headers"] = "Content-Disposition, X-SIGDEI-Snapshot-Hash"
        return response


class CrossReportDataView(APIView):
    """Dados estruturados oficiais do relatório de impacto cruzado (RF33)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        data = ReportFacade().get_cross_report_data(
            user=request.user,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
        )
        return Response(data, status=status.HTTP_200_OK)


class CrossReportPdfView(APIView):
    """Exportação PDF oficial do relatório de impacto cruzado IC-01..IC-04 (RF33)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        pdf_bytes, filename, snapshot_hash = ReportFacade().generate_cross_pdf(
            user=request.user,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            ip_origem=extract_client_ip(request),
        )
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["X-SIGDEI-Snapshot-Hash"] = snapshot_hash
        response["Access-Control-Expose-Headers"] = "Content-Disposition, X-SIGDEI-Snapshot-Hash"
        return response
