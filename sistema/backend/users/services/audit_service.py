"""Auditoria de segurança transacional e decorador transversal (Seção 22 e 32)."""

from __future__ import annotations

import logging
import time
import uuid
from functools import wraps
from typing import Any, Callable, Protocol

from users.models import AuditoriaSeguranca, Users

logger = logging.getLogger("sigdei.security")

SENSITIVE_KEYS = frozenset(
    {
        "senha",
        "password",
        "nova_senha",
        "senha_atual",
        "confirmar_senha",
        "senha_hash",
        "resposta",
        "resposta_seguranca",
        "resposta_seguranca_hash",
        "token",
        "access",
        "refresh",
    }
)


def extract_client_ip(request: Any) -> str | None:
    """Usa estritamente REMOTE_ADDR sem confiar em headers X-Forwarded-For forjados pelo cliente."""
    if request is None:
        return None
    meta = getattr(request, "META", {}) or {}
    addr = meta.get("REMOTE_ADDR")
    return str(addr).strip() if addr else None


def sanitize_metadata(metadados: dict[str, Any] | None) -> dict[str, Any]:
    if not metadados:
        return {}
    return {
        k: v
        for k, v in metadados.items()
        if str(k).lower() not in SENSITIVE_KEYS
    }


class SecurityAuditLogger(Protocol):
    """Contrato ISP para registro de eventos de segurança sem expor dados sensíveis."""

    def log_event(
        self,
        *,
        tipo_operacao: str,
        status: str,
        usuario_responsavel: Users | None = None,
        usuario_afetado: Users | None = None,
        matricula_referencia: str = "",
        ip_origem: str | None = None,
        correlation_id: uuid.UUID | None = None,
        metadados: dict[str, Any] | None = None,
    ) -> AuditoriaSeguranca:
        ...


class DatabaseSecurityAuditLogger:
    """Persistência atômica de eventos de segurança no PostgreSQL."""

    def log_event(
        self,
        *,
        tipo_operacao: str,
        status: str,
        usuario_responsavel: Users | None = None,
        usuario_afetado: Users | None = None,
        matricula_referencia: str = "",
        ip_origem: str | None = None,
        correlation_id: uuid.UUID | None = None,
        metadados: dict[str, Any] | None = None,
    ) -> AuditoriaSeguranca:
        safe_meta = sanitize_metadata(metadados)
        return AuditoriaSeguranca.objects.create(
            tipo_operacao=tipo_operacao,
            status=status,
            usuario_responsavel=usuario_responsavel,
            usuario_afetado=usuario_afetado,
            matricula_referencia=str(matricula_referencia or "")[:100],
            ip_origem=ip_origem,
            correlation_id=correlation_id or uuid.uuid4(),
            metadados=safe_meta,
        )


def measure_security_timing(operation_name: str) -> Callable:
    """Decorator transversal (GoF Decorator) para medição segura de latência sem logar credenciais."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            started = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                logger.debug("security_op=%s duration_ms=%.2f", operation_name, elapsed_ms)

        return wrapper

    return decorator
