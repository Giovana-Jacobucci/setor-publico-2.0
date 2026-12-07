"""Endpoints de saúde operacional (/health/live/ e /health/ready/) sem exposição de segredos."""

from __future__ import annotations

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from ai_docs.services.health_service import AssistantHealthService


@require_GET
def health_live(_request):
    """Liveness: confirma que o processo Django está ativo."""
    return JsonResponse({"status": "ok", "service": "sigdei-backend"}, status=200)


@require_GET
def health_ready(_request):
    """Readiness: valida PostgreSQL (obrigatório) e Ollama (degradação controlada)."""
    db_ok = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        db_ok = True
    except Exception:
        db_ok = False

    assistant_status = "unavailable"
    try:
        ai_info = AssistantHealthService().check_status()
        assistant_status = "ok" if ai_info.get("status") == "DISPONIVEL" else "degraded"
    except Exception:
        assistant_status = "unavailable"

    if not db_ok:
        return JsonResponse(
            {
                "status": "unavailable",
                "database": "error",
                "assistant": assistant_status,
            },
            status=503,
        )

    overall = "ok" if assistant_status == "ok" else "degraded"
    return JsonResponse(
        {
            "status": overall,
            "database": "ok",
            "assistant": assistant_status,
        },
        status=200,
    )
