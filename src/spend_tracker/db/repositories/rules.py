"""Learned rules and starter rule settings: plain loads and stores, no rule logic."""

import datetime as dt

from sqlalchemy import func, select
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
