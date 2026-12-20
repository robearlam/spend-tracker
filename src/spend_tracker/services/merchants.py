"""Merchant renames: rename a merchant everywhere, and the aliases that remember it.

Nothing here commits except ``delete_alias``: ``rename_all`` belongs to the caller's unit of work.
"""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import merchants as store
from spend_tracker.db.repositories import rules as rule_store
from spend_tracker.domain.categorisation import RuleKind, normalise_text
from spend_tracker.domain.errors import AliasNotFoundError
from spend_tracker.domain.merchant import merchant_key
from spend_tracker.domain.thresholds import MERCHANT_NAME_MAX_LENGTH
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AliasView:
    id: int
    source: str  # the old name (upper case)
    target: str  # the new name as typed


def load_alias_map(session: Session) -> dict[str, str]:
    """Every alias as ``{old name key: new name}``."""
    return {alias.source_key: alias.target_name for alias in store.all_aliases(session)}


def count_for_merchant(session: Session, merchant: str) -> int:
    """How many transactions carry this merchant (ignoring case)."""
    return store.count_transactions(session, merchant_key(merchant))


def list_aliases(session: Session) -> list[AliasView]:
    """The aliases, ordered by the old name."""
    views = [AliasView(a.id, a.source_key, a.target_name) for a in store.all_aliases(session)]
    return sorted(views, key=lambda view: (view.source, view.id))


def rename_all(session: Session, clock: Clock, from_merchant: str, to_merchant: str) -> int:
    """Rename every transaction from a merchant, and every future one, to ``to_merchant``.

    Stores the alias (old name to new name), drops an alias that pointed the other way, re-points
    aliases that targeted the old name, and moves a learned merchant rule to the new name (merging
    into the rule that already has it). Returns how many transactions were renamed. Does not
    commit.
    """
    old_key = merchant_key(from_merchant)
    new_key = merchant_key(to_merchant)
    store.repoint_aliases(session, old_key, to_merchant)
    if new_key != old_key:
        reverse = store.find_alias(session, new_key)
        if reverse is not None:
            store.delete_alias(session, reverse)
    store.upsert_alias(session, old_key, to_merchant, clock.now())
    renamed = store.rename_transactions(session, old_key, to_merchant)

    new_value = new_key[:MERCHANT_NAME_MAX_LENGTH]
    old_rule = rule_store.find(session, str(RuleKind.MERCHANT), normalise_text(from_merchant))
    if old_rule is not None and old_rule.value != new_value:
        if rule_store.find(session, str(RuleKind.MERCHANT), new_value) is not None:
            rule_store.delete(session, old_rule)
        else:
            old_rule.value = new_value
            session.flush()
    logger.info("Merchant renamed: %d transactions", renamed)
    return renamed


def delete_alias(session: Session, alias_id: int) -> None:
    """Forget an alias; transactions already renamed keep their name. One commit."""
    alias = store.get_alias(session, alias_id)
    if alias is None:
        raise AliasNotFoundError
    store.delete_alias(session, alias)
    session.commit()
    logger.info("Merchant alias deleted: id %d", alias_id)
