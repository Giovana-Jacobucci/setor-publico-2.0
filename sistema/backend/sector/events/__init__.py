"""Eventos de domínio e padrão Observer pós-commit do SIGDEI."""

from .domain_events import AttendanceRegistered
from .handlers import OperationalTelemetryHandler, get_default_event_bus
from .publisher import DomainEventBus

__all__ = [
    "AttendanceRegistered",
    "DomainEventBus",
    "OperationalTelemetryHandler",
    "get_default_event_bus",
]
