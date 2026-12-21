"""Merchant aliases and merchant renames: plain loads and stores, no rules."""

import datetime as dt
from typing import Any, cast

from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.orm import Session

from spend_tracker.db.models import MerchantAlias, Transaction


def all_aliases(session: Session) -> list[MerchantAlias]:
    """Every alias, oldest first."""
    return list(session.scalars(select(MerchantAlias).order_by(MerchantAlias.id)))


def find_alias(session: Session, source_key: str) -> MerchantAlias | None:
    return session.scalars(
        select(MerchantAlias).where(MerchantAlias.source_key == source_key)
    ).one_or_none()


def get_alias(session: Session, alias_id: int) -> MerchantAlias | None:
    return session.get(MerchantAlias, alias_id)


def upsert_alias(
    session: Session, source_key: str, target_name: str, created_at: dt.datetime
) -> MerchantAlias:
    """Create the alias, or point an existing one at a new name."""
    alias = find_alias(session, source_key)
    if alias is None:
        alias = MerchantAlias(source_key=source_key, target_name=target_name, created_at=created_at)
        session.add(alias)
    else:
        alias.target_name = target_name
    session.flush()
    return alias


def delete_alias(session: Session, alias: MerchantAlias) -> None:
    session.delete(alias)
    session.flush()


def repoint_aliases(session: Session, old_key: str, new_name: str) -> int:
    """Aliases whose target is the old name now target the new one; how many."""
    result = session.execute(
        update(MerchantAlias)
        .where(func.st_key(MerchantAlias.target_name) == old_key)
        .values(target_name=new_name)
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def count_transactions(session: Session, key: str) -> int:
    """How many transactions have this merchant (``key`` is ``normalise_text`` of the name)."""
    return int(
        session.scalar(
            select(func.count(Transaction.id)).where(func.st_key(Transaction.merchant) == key)
        )
        or 0
    )


def rename_transactions(session: Session, key: str, new_name: str) -> int:
    """Give every transaction with this merchant (ignoring case) the new name; how many."""
    result = session.execute(
        update(Transaction)
        .where(func.st_key(Transaction.merchant) == key)
        .values(merchant=new_name)
    )
    return int(cast("CursorResult[Any]", result).rowcount)
