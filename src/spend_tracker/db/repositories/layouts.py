"""Stored statement layouts: what the user corrected for a header row."""

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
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

    One ``INSERT ... ON CONFLICT DO UPDATE``, so two writers on one signature leave one row.
    Does not commit: the caller's unit of work does.
    """
    statement = insert(StatementLayout).values(
        signature=signature, date_choice=date_choice, has_balance_column=has_balance_column
    )
    excluded = statement.excluded
    session.execute(
        statement.on_conflict_do_update(
            index_elements=[StatementLayout.signature],
            set_={
                "date_choice": func.coalesce(excluded.date_choice, StatementLayout.date_choice),
                "has_balance_column": func.coalesce(
                    excluded.has_balance_column, StatementLayout.has_balance_column
                ),
            },
        )
    )
    session.expire_all()


def delete_by_signature(session: Session, signature: str) -> None:
    """Forget the stored layout for this signature, if there is one. Does not commit."""
    session.execute(delete(StatementLayout).where(StatementLayout.signature == signature))
    session.expire_all()
