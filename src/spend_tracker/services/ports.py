"""Ports: the things the application reaches outside itself through."""

from datetime import date, datetime
from typing import Protocol


class Clock(Protocol):
    """Source of the current time (timezone-aware UTC)."""

    def now(self) -> datetime: ...

    def today(self) -> date: ...
