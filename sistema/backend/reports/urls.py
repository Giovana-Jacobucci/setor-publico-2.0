from django.urls import path

from .views import (
    CrossReportDataView,
    CrossReportPdfView,
    SectorReportDataView,
    SectorReportPdfView,
)

urlpatterns = [
    path("relatorios/setorial/", SectorReportDataView.as_view(), name="relatorio-setorial-data"),
    path("relatorios/setorial/pdf/", SectorReportPdfView.as_view(), name="relatorio-setorial-pdf"),
    path("relatorios/impacto-cruzado/", CrossReportDataView.as_view(), name="relatorio-cruzado-data"),
    path("relatorios/impacto-cruzado/pdf/", CrossReportPdfView.as_view(), name="relatorio-cruzado-pdf"),
]
