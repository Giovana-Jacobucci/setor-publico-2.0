"""Observadores operacionais reais registrados no barramento de eventos."""

from __future__ import annotations

import logging

from .domain_events import AttendanceRegistered
from .publisher import DomainEventBus


logger = logging.getLogger("sigdei.operational")


class OperationalTelemetryHandler:
    """Registra contagem operacional e log seguro de atendimentos confirmados."""

    def __init__(self) -> None:
        self.total_registered_by_sector: dict[str, int] = {}
        self.last_events: list[AttendanceRegistered] = []

    def handle(self, event: AttendanceRegistered) -> None:
        self.total_registered_by_sector[event.setor_codigo] = (
            self.total_registered_by_sector.get(event.setor_codigo, 0) + 1
        )
        self.last_events.append(event)
        if len(self.last_events) > 100:
            self.last_events.pop(0)
        logger.info(
            "attendance_registered id=%s setor=%s data=%s corr=%s",
            event.atendimento_id,
            event.setor_codigo,
            event.data_atendimento.isoformat(),
            event.correlation_id,
        )


_default_telemetry_handler = OperationalTelemetryHandler()
_default_event_bus = DomainEventBus()
_default_event_bus.subscribe(_default_telemetry_handler)


def get_default_event_bus() -> DomainEventBus:
    return _default_event_bus


def get_default_telemetry_handler() -> OperationalTelemetryHandler:
    return _default_telemetry_handler
