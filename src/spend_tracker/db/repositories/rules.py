"""Learned rules and starter rule settings: plain loads and stores, no rule logic."""

import datetime as dt
from typing import Any, cast

from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.orm import Session

from spend_tracker.db.models import LearnedRule, StarterRuleSetting, Transaction
from spend_tracker.domain.transaction_type import TransactionType


def all_learned(session: Session) -> list[LearnedRule]:
    """Every learned rule, oldest first."""
    return list(session.scalars(select(LearnedRule).order_by(LearnedRule.id)))


def find(session: Session, kind: str, value: str) -> LearnedRule | None:
    return session.scalars(
        select(LearnedRule).where(LearnedRule.kind == kind, LearnedRule.value == value)
    ).one_or_none()


def insert(
    session: Session, kind: str, value: str, category_id: int, created_at: dt.datetime
) -> LearnedRule:
    rule = LearnedRule(kind=kind, value=value, category_id=category_id, created_at=created_at)
    session.add(rule)
    session.flush()
    return rule


def get(session: Session, rule_id: int) -> LearnedRule | None:
    return session.get(LearnedRule, rule_id)


def delete(session: Session, rule: LearnedRule) -> None:
    session.delete(rule)
    session.flush()


def count_learned(session: Session, category_id: int) -> int:
    """How many learned rules point at this category."""
    return int(
        session.scalar(
            select(func.count(LearnedRule.id)).where(LearnedRule.category_id == category_id)
        )
        or 0
    )


def move_learned(session: Session, from_id: int, to_id: int) -> int:
    """Point every learned rule of one category at another; how many moved."""
    result = session.execute(
        update(LearnedRule).where(LearnedRule.category_id == from_id).values(category_id=to_id)
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def set_starter(
    session: Session, key: str, *, enabled: bool | None = None, category_id: int | None = None
) -> StarterRuleSetting:
    """Create or update what the user changed about a starter rule. A value left as ``None`` keeps
    what the row has (a new row starts enabled and with no pinned category)."""
    setting = session.get(StarterRuleSetting, key)
    if setting is None:
        setting = StarterRuleSetting(rule_key=key, enabled=True, category_id=None)
        session.add(setting)
    if enabled is not None:
        setting.enabled = enabled
    if category_id is not None:
        setting.category_id = category_id
    session.flush()
    return setting


def starter_settings(session: Session) -> dict[str, StarterRuleSetting]:
    """What the user changed about starter rules, by the rule's stable key."""
    return {setting.rule_key: setting for setting in session.scalars(select(StarterRuleSetting))}


def match_inputs(session: Session) -> list[tuple[str, str, int]]:
    """``(merchant, description, how many)`` of the stored transactions that can be categorised
    (repayments are not), grouped in SQL so rule match counts never walk every row."""
    rows = session.execute(
        select(
            Transaction.merchant,
            Transaction.original_description,
            func.count(Transaction.id),
        )
        .where(Transaction.type != TransactionType.REPAYMENT)
        .group_by(Transaction.merchant, Transaction.original_description)
    )
    return [(str(row[0]), str(row[1]), int(row[2])) for row in rows]
