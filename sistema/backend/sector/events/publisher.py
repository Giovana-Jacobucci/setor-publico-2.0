"""Publicador de eventos de domínio acoplado ao commit transacional do PostgreSQL."""

from __future__ import annotations

import logging
from typing import Callable, Protocol

from django.db import transaction

from .domain_events import AttendanceRegistered


logger = logging.getLogger("sigdei.events")


class DomainEventHandler(Protocol):
    """Contrato de observador (Observer) para eventos de domínio."""

    def handle(self, event: AttendanceRegistered) -> None:
        ...


class DomainEventPublisher(Protocol):
    """Contrato DIP para publicação pós-commit."""

    def publish_after_commit(self, event: AttendanceRegistered) -> None:
        ...


class DomainEventBus:
    """Despacha eventos somente após `transaction.on_commit` isolando falhas de observadores."""

    def __init__(self) -> None:
        self._handlers: list[DomainEventHandler | Callable[[AttendanceRegistered], None]] = []

    def subscribe(self, handler: DomainEventHandler | Callable[[AttendanceRegistered], None]) -> None:
        if handler not in self._handlers:
            self._handlers.append(handler)

    def unsubscribe(self, handler: DomainEventHandler | Callable[[AttendanceRegistered], None]) -> None:
        if handler in self._handlers:
            self._handlers.remove(handler)

    def publish_after_commit(self, event: AttendanceRegistered) -> None:
        handlers_snapshot = list(self._handlers)

        def _dispatch() -> None:
            for handler in handlers_snapshot:
                try:
                    if hasattr(handler, "handle"):
                        handler.handle(event)
                    else:
                        handler(event)
                except Exception:  # pragma: no cover - isolamento contra falha de observador
                    logger.exception(
                        "Falha não crítica em observador pós-commit para evento %s.",
                        event.correlation_id,
                    )

        transaction.on_commit(_dispatch)
