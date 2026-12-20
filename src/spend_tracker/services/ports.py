"""Ports: the things the application reaches outside itself through."""

from datetime import date, datetime
from typing import Protocol

from spend_tracker.domain.statement_reader.models import ExtractedDocument


class Clock(Protocol):
    """Source of the current time (timezone-aware UTC)."""

    def now(self) -> datetime: ...

    def today(self) -> date: ...


class PdfExtractor(Protocol):
    """Turns PDF bytes into text lines and tables; raises ``UnreadablePdfError`` when it can't."""

    def extract(self, file_name: str, content: bytes) -> ExtractedDocument: ...
