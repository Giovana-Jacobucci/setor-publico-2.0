"""Processadores especializados por setor usando o padrão GoF Template Method."""

from .banco_povo import BancoPovoAttendanceProcessor
from .base import AttendanceCommand, AttendanceResult, BaseAttendanceProcessor
from .pat import PATAttendanceProcessor
from .procon import ProconAttendanceProcessor
from .sebrae import SebraeAttendanceProcessor

__all__ = [
    "AttendanceCommand",
    "AttendanceResult",
    "BancoPovoAttendanceProcessor",
    "BaseAttendanceProcessor",
    "PATAttendanceProcessor",
    "ProconAttendanceProcessor",
    "SebraeAttendanceProcessor",
]
