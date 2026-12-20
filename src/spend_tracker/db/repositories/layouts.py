"""Stored statement layouts: what the user corrected for a header row."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import StatementLayout


def find_by_signature(session: Session, signature: str) -> StatementLayout | None:
    return session.scalars(
        select(StatementLayout).where(StatementLayout.signature == signature)
    ).one_or_none()


def upsert(
    session: Session, signature: str, date_choice: str | None, has_balance_column: bool | None
) -> None:
    """Save the corrected fields for this signature; a field left None keeps what is stored.

    Does not commit: the caller's unit of work does.
    """
    layout = find_by_signature(session, signature)
    if layout is None:
        layout = StatementLayout(signature=signature)
        session.add(layout)
    if date_choice is not None:
        layout.date_choice = date_choice
    if has_balance_column is not None:
        layout.has_balance_column = has_balance_column
