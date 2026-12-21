"""Dismissed recommendations: read them all, set or replace one, and remove one."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import DismissedRecommendation


def all_dismissals(session: Session) -> dict[tuple[str, str], int]:
    """Every dismissal as ``(kind, key)`` to the amount it was dismissed at: one query."""
    return {
        (str(row[0]), str(row[1])): int(row[2])
        for row in session.execute(
            select(
                DismissedRecommendation.kind,
                DismissedRecommendation.key,
                DismissedRecommendation.amount_minor,
            )
        )
    }


def upsert(session: Session, kind: str, key: str, amount_minor: int) -> None:
    """Dismiss ``(kind, key)`` at this amount, replacing an earlier dismissal. Does not commit."""
    existing = session.scalar(
        select(DismissedRecommendation).where(
            DismissedRecommendation.kind == kind, DismissedRecommendation.key == key
        )
    )
    if existing is None:
        session.add(DismissedRecommendation(kind=kind, key=key, amount_minor=amount_minor))
    else:
        existing.amount_minor = amount_minor


def delete_one(session: Session, kind: str, key: str) -> None:
    """Remove the dismissal, if there is one. Does not commit."""
    session.execute(
        delete(DismissedRecommendation).where(
            DismissedRecommendation.kind == kind, DismissedRecommendation.key == key
        )
    )
