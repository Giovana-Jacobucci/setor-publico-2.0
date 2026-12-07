"""Limitação de tentativas e proteção contra força bruta no PostgreSQL (Seção 23).

Funciona de forma consistente em ambientes multi-processo sem depender de Redis
e sem confiar em headers X-Forwarded-For forjados por clientes.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import Throttled

from users.models import ControleTentativaSeguranca


class SecurityRateLimiter:
    """Gerencia contadores por conta e por IP de origem com bloqueio temporário progressivo."""

    def _policy(self) -> dict[str, int]:
        cfg = getattr(settings, "SECURITY_POLICY", {})
        return {
            "max_attempts": int(cfg.get("LOGIN_MAX_ATTEMPTS", 5)),
            "window_seconds": int(cfg.get("LOGIN_ATTEMPT_WINDOW_SECONDS", 300)),
            "lockout_seconds": int(cfg.get("SECURITY_LOCKOUT_SECONDS", 300)),
        }

    def check_allowed(self, *, keys: list[str]) -> None:
        now = timezone.now()
        blocked = (
            ControleTentativaSeguranca.objects.filter(chave__in=keys, bloqueado_ate__gt=now)
            .order_by("-bloqueado_ate")
            .first()
        )
        if blocked and blocked.bloqueado_ate:
            wait_seconds = max(1, int((blocked.bloqueado_ate - now).total_seconds()))
            raise Throttled(
                wait=wait_seconds,
                detail="Muitas tentativas inválidas. Aguarde alguns minutos antes de tentar novamente.",
            )

    @transaction.atomic
    def record_failure(self, *, keys: list[str]) -> bool:
        """Incrementa contador de falha e retorna True se disparou bloqueio temporário."""
        policy = self._policy()
        now = timezone.now()
        window_delta = timedelta(seconds=policy["window_seconds"])
        triggered_lock = False

        for key in keys:
            record, created = ControleTentativaSeguranca.objects.select_for_update().get_or_create(
                chave=key,
                defaults={"tentativas": 0, "janela_inicio": now, "nivel_bloqueio": 0},
            )
            if not created and (now - record.janela_inicio) > window_delta and (
                record.bloqueado_ate is None or record.bloqueado_ate <= now
            ):
                record.tentativas = 0
                record.janela_inicio = now

            record.tentativas += 1
            if record.tentativas >= policy["max_attempts"]:
                record.nivel_bloqueio = min(record.nivel_bloqueio + 1, 4)
                lock_seconds = policy["lockout_seconds"] * record.nivel_bloqueio
                record.bloqueado_ate = now + timedelta(seconds=lock_seconds)
                record.tentativas = 0
                record.janela_inicio = now
                triggered_lock = True
            record.save()

        return triggered_lock

    @transaction.atomic
    def reset(self, *, keys: list[str]) -> None:
        ControleTentativaSeguranca.objects.filter(chave__in=keys).delete()
