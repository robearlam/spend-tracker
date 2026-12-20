"""The unit-of-work type, re-exported so ``web/`` can annotate it without importing SQLAlchemy."""

from sqlalchemy.orm import Session as Session

__all__ = ["Session"]
