"""Rules: categorise transactions, learn a rule from a hand-made choice, list the rules.

The pure matching lives in ``domain/categorisation.py``; this module builds its inputs from the
database. Nothing here commits: each caller is one unit of work and commits once.
"""

import datetime as dt
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, LearnedRule, Transaction
from spend_tracker.db.repositories import flags as flag_store
from spend_tracker.db.repositories import rules as rule_store
from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.categorisation import (
    CategorisedBy,
    LearnedRuleSpec,
    RuleKind,
    StarterRuleSpec,
    categorise,
    matches_learned,
    matches_starter,
    normalise_text,
)
from spend_tracker.domain.errors import (
    DuplicateRuleError,
    RuleNotFoundError,
    RuleValueError,
    RuleValueTooLongError,
    UnknownCategoryError,
)
from spend_tracker.domain.starter_rules import StarterRule, load_starter_rules
from spend_tracker.domain.thresholds import RULE_VALUE_MAX_LENGTH, RULES_PAGE_SIZE
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services.paging import Pagination, build_pagination
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)

SOURCE_ALL = "all"
SOURCE_YOURS = "yours"
SOURCE_STARTER = "starter"
SOURCES = (SOURCE_ALL, SOURCE_YOURS, SOURCE_STARTER)


@dataclass(frozen=True, slots=True)
class Assignment:
    """The category a transaction goes into and how it got there."""

    category_id: int
    name: str
    colour_index: int
    categorised_by: CategorisedBy
    rule_ref: str = ""  # "learned:<id>" or "starter:<key>"; empty when no rule applied


@dataclass(frozen=True, slots=True)
class _CategoryInfo:
    id: int
    name: str
    colour_index: int


class Categoriser:
    """Assigns categories from the rules as they stood when it was loaded."""

    def __init__(
        self,
        learned: list[LearnedRuleSpec],
        starter: list[StarterRuleSpec],
        categories: dict[int, _CategoryInfo],
        other_id: int,
    ) -> None:
        self._learned = learned
        self._starter = starter
        self._categories = categories
        self._other = categories[other_id]

    def assign(self, description: str, merchant: str, kind: TransactionType | str) -> Assignment:
        match = categorise(
            description,
            merchant,
            self._learned,
            self._starter,
            repayment=kind == TransactionType.REPAYMENT,
        )
        if match is None:
            category, by, ref = self._other, CategorisedBy.NONE, ""
        else:
            category, by = self._categories[match.category_id], match.categorised_by
            ref = match.rule_ref
        return Assignment(category.id, category.name, category.colour_index, by, ref)

    def with_rule(self, spec: LearnedRuleSpec) -> "Categoriser":
        """A copy in which the learned rule with this id is replaced by ``spec`` (or ``spec`` is
        added when there is no such rule yet): used to ask what an unsaved edit would own."""
        learned = [rule for rule in self._learned if rule.id != spec.id]
        learned.append(spec)
        return Categoriser(learned, self._starter, self._categories, self._other.id)


@dataclass(frozen=True, slots=True)
class _ResolvedStarter:
    rule: StarterRule
    category_id: int | None  # None: its category is gone, so the rule is inactive
    enabled: bool


def _categories(session: Session) -> list[Category]:
    return list(session.scalars(select(Category).order_by(Category.sort_order, Category.id)))


def _resolve_starters(session: Session, categories: list[Category]) -> list[_ResolvedStarter]:
    """Each shipped rule with its category: the user's override, else the default category's row
    (found by its stable name key). A rule whose category cannot be found is inactive; it never
    brings a deleted category back."""
    by_name_key = {category.name_key: category.id for category in categories}
    default_names = {category.key: category.name.lower() for category in DEFAULT_CATEGORIES}
    settings = rule_store.starter_settings(session)
    resolved: list[_ResolvedStarter] = []
    for rule in load_starter_rules():
        setting = settings.get(rule.key)
        category_id = (
            setting.category_id
            if setting is not None and setting.category_id is not None
            else by_name_key.get(default_names[rule.category_key])
        )
        enabled = setting.enabled if setting is not None else True
        resolved.append(_ResolvedStarter(rule, category_id, enabled))
    return resolved


def pin_starter_rules(session: Session, from_id: int, to_id: int) -> int:
    """Make every starter rule that now resolves to ``from_id`` point at ``to_id`` by id; how many.

    A starter rule finds its default category by name, so a rename or a delete would lose it (or a
    new category with the old name would capture it). Pinning writes the choice down as an override
    row, keeping the rule's on/off setting. Rename pins a category to itself; delete pins to the
    target. Does not commit: it belongs to the caller's unit of work.
    """
    pinned = 0
    for item in _resolve_starters(session, _categories(session)):
        if item.category_id == from_id:
            rule_store.set_starter(session, item.rule.key, category_id=to_id)
            pinned += 1
    return pinned


def starter_rule_count(session: Session, category_id: int) -> int:
    """How many starter rules (on or off) now resolve to this category."""
    return sum(
        1
        for item in _resolve_starters(session, _categories(session))
        if item.category_id == category_id
    )


def _learned_spec(rule_id: int, kind: str, value: str, category_id: int) -> LearnedRuleSpec:
    return LearnedRuleSpec(rule_id, RuleKind(kind), value, category_id)


def load_categoriser(session: Session) -> Categoriser:
    """A categoriser for the rules now in the database (loaded once, used for a whole import)."""
    categories = _categories(session)
    info = {c.id: _CategoryInfo(c.id, c.name, c.colour_index) for c in categories}
    other_id = next(c.id for c in categories if c.is_other)
    learned = [
        _learned_spec(rule.id, rule.kind, rule.value, rule.category_id)
        for rule in rule_store.all_learned(session)
    ]
    starter = [
        StarterRuleSpec(
            key=item.rule.key,
            keyword=item.rule.keyword,
            category_id=item.category_id,
            enabled=item.enabled,
        )
        for item in _resolve_starters(session, categories)
        if item.category_id is not None
    ]
    return Categoriser(learned, starter, info, other_id)


# -- learning -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LearnedResult:
    id: int
    kind: RuleKind
    value: str
    created: bool  # False when an existing rule was re-taught a new category


def learn_rule(
    session: Session, clock: Clock, *, merchant: str, keyword: str, category_id: int
) -> LearnedResult:
    """Remember a category choice. A blank keyword, or one equal to the merchant, makes a
    ``merchant`` rule; any other text is a ``keyword`` rule. Teaching the same value again
    changes that rule's category and keeps its created date. Does not commit."""
    check_keyword_length(keyword)
    merchant_value = normalise_text(merchant)[:RULE_VALUE_MAX_LENGTH]
    keyword_value = normalise_text(keyword)
    if not keyword_value or keyword_value == merchant_value:
        kind, value = RuleKind.MERCHANT, merchant_value
    else:
        kind, value = RuleKind.KEYWORD, keyword_value
    existing = rule_store.find(session, str(kind), value)
    if existing is not None:
        existing.category_id = category_id
        session.flush()
        return LearnedResult(existing.id, kind, value, created=False)
    inserted = rule_store.insert(session, str(kind), value, category_id, clock.now())
    return LearnedResult(inserted.id, kind, value, created=True)


def check_keyword_length(keyword: str) -> None:
    """Refuse a keyword that would not fit the rule column (it is never cut short).

    Raises ``RuleValueTooLongError``."""
    if len(normalise_text(keyword)) > RULE_VALUE_MAX_LENGTH:
        raise RuleValueTooLongError


def _winning_ids(
    session: Session,
    *,
    kind: RuleKind,
    value: str,
    category_id: int,
    exclude_id: int | None,
    rule_id: int | None = None,
) -> list[int]:
    """The ids of the transactions this rule would own: the ones it matches, may move, and that
    the categoriser would give to it rather than to another rule (learned beats starter, the
    longest keyword wins, a merchant rule beats a keyword rule of the same length).

    ``rule_id`` is the saved rule being edited; without it the rule saved with this kind and
    value is used, or a new one is imagined (so a rule not yet saved can be counted).
    ``recategorise_matching`` moves exactly these, and the edit preview counts them.
    """
    key = normalise_text(value)
    other_id = session.scalars(select(Category.id).where(Category.is_other)).one()
    if rule_id is None:
        saved = rule_store.find(session, str(kind), key)
        if saved is not None:
            rule_id = saved.id
        else:
            rule_id = max((rule.id for rule in rule_store.all_learned(session)), default=0) + 1
    spec = _learned_spec(rule_id, str(kind), key, category_id)
    categoriser = load_categoriser(session).with_rule(spec)
    ref = f"learned:{spec.id}"
    return [
        row_id
        for row_id, description, merchant, row_type in transaction_queries.recategorise_candidates(
            session, kind=str(kind), value=key, other_id=other_id, exclude_id=exclude_id
        )
        if categoriser.assign(description, merchant, row_type).rule_ref == ref
    ]


def recategorise_matching(
    session: Session, *, kind: RuleKind, value: str, category_id: int, exclude_id: int | None
) -> int:
    """Move the other transactions a rule owns into its category; how many moved.

    A transaction moves only when this rule is the one the categoriser picks for it: a longer
    keyword, or a merchant rule of equal length, keeps what it owns. Skips the excluded id,
    repayments, anything the user categorised by hand, and anything reviewed that is no longer in
    Other. Does not commit (T009, T011 and T012 share this step).
    """
    ids = _winning_ids(
        session, kind=kind, value=value, category_id=category_id, exclude_id=exclude_id
    )
    transaction_queries.set_categories(session, ids, category_id)
    flag_store.clear_resolved_uncategorised(session)
    return len(ids)


@dataclass(frozen=True, slots=True)
class CategoryChange:
    created: bool  # a new learned rule was made (False: none, or an existing one was re-taught)
    moved: int  # other transactions the rule moved


def set_user_category(
    session: Session,
    clock: Clock,
    found: Transaction,
    category_id: int,
    *,
    remember_rule: bool,
    keyword: str,
    merchant_before: str,
) -> CategoryChange:
    """Put a transaction in a category the user chose, and maybe teach a rule from it.

    The transaction is marked ``categorised_by = user``. With ``remember_rule`` the choice becomes
    a learned rule (``keyword`` is its text; blank, or the merchant as it was before an edit, means
    the merchant) and the other transactions it owns are moved. Every "couldn't categorise" flag
    whose transaction now has a category is cleared. Does not commit: the edit drawer and the
    review card share this step.
    """
    return set_user_categories(
        session,
        clock,
        [found],
        category_id,
        remember_rule=remember_rule,
        keyword=keyword,
        merchant=found.merchant,
        merchant_before=merchant_before,
    )


def set_user_categories(
    session: Session,
    clock: Clock,
    found: Sequence[Transaction],
    category_id: int,
    *,
    remember_rule: bool,
    keyword: str,
    merchant: str,
    merchant_before: str,
) -> CategoryChange:
    """``set_user_category`` for several transactions at once (a review group, ADR-009).

    All of them get the category, then at most one rule is learned from ``merchant`` and
    ``keyword`` and one re-categorisation pass runs: it never touches the transactions just
    saved, which are now the user's own. Does not commit.
    """
    for transaction in found:
        transaction.category_id = category_id
        transaction.categorised_by = str(CategorisedBy.USER)
    session.flush()
    created = False
    moved = 0
    if remember_rule:
        if normalise_text(keyword) == normalise_text(merchant_before):
            keyword = ""  # the pre-filled keyword was the merchant: it now means the new one
        learned = learn_rule(
            session, clock, merchant=merchant, keyword=keyword, category_id=category_id
        )
        created = learned.created
        moved = recategorise_matching(
            session,
            kind=learned.kind,
            value=learned.value,
            category_id=category_id,
            exclude_id=None,
        )
        logger.info("Rule learned: id %d, %d transactions moved", learned.id, moved)
    flag_store.clear_resolved_uncategorised(session)
    return CategoryChange(created=created, moved=moved)


# -- listing ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RuleView:
    source: str  # "yours" or "starter"
    keyword: str
    kind: str | None  # "merchant" or "keyword" for a learned rule
    category_name: str
    colour_index: int
    matches: int
    created_on: dt.date | None
    enabled: bool
    newest: bool
    rule_id: int | None  # a learned rule's id (None for a starter rule)
    starter_key: str | None  # a starter rule's stable key (None for a learned rule)


@dataclass(frozen=True, slots=True)
class RuleList:
    rows: list[RuleView]
    search: str
    source: str
    pagination: Pagination


@dataclass(frozen=True, slots=True)
class _Candidate:
    """A rule before its match count is worked out."""

    source: str
    keyword: str
    kind: str | None
    category: Category
    created_at: dt.datetime | None
    enabled: bool
    newest: bool
    learned: LearnedRuleSpec | None
    starter: StarterRuleSpec | None


def _matches(candidate: _Candidate, inputs: list[tuple[str, str, int]]) -> int:
    total = 0
    for merchant, description, count in inputs:
        if candidate.learned is not None:
            hit = matches_learned(candidate.learned, description, merchant)
        elif candidate.starter is not None:
            hit = matches_starter(candidate.starter, description)
        else:
            hit = False
        if hit:
            total += count
    return total


def list_rules(session: Session, *, search: str, source: str, page: int) -> RuleList:
    """The learned rules (newest first) then the starter rules (by keyword), filtered and paged.

    ``search`` matches keyword text (ignoring case); an unknown ``source`` means all, and a page
    out of range is clamped. Match counts are worked out only for the rows on the page.
    """
    chosen = source if source in SOURCES else SOURCE_ALL
    term = normalise_text(search)
    categories = _categories(session)
    by_id = {category.id: category for category in categories}

    learned_rows = sorted(rule_store.all_learned(session), key=lambda r: (r.created_at, r.id))
    newest_id = learned_rows[-1].id if learned_rows else None
    candidates: list[_Candidate] = []
    if chosen in (SOURCE_ALL, SOURCE_YOURS):
        for rule in reversed(learned_rows):
            spec = _learned_spec(rule.id, rule.kind, rule.value, rule.category_id)
            candidates.append(
                _Candidate(
                    source=SOURCE_YOURS,
                    keyword=rule.value,
                    kind=rule.kind,
                    category=by_id[rule.category_id],
                    created_at=rule.created_at,
                    enabled=True,
                    newest=rule.id == newest_id,
                    learned=spec,
                    starter=None,
                )
            )
    if chosen in (SOURCE_ALL, SOURCE_STARTER):
        starters = [
            (item, item.category_id)
            for item in _resolve_starters(session, categories)
            if item.category_id is not None
        ]
        for item, category_id in sorted(starters, key=lambda s: (s[0].rule.keyword, s[0].rule.key)):
            candidates.append(
                _Candidate(
                    source=SOURCE_STARTER,
                    keyword=item.rule.keyword,
                    kind=None,
                    category=by_id[category_id],
                    created_at=None,
                    enabled=item.enabled,
                    newest=False,
                    learned=None,
                    starter=StarterRuleSpec(
                        item.rule.key, item.rule.keyword, category_id, item.enabled
                    ),
                )
            )
    if term:
        candidates = [c for c in candidates if term in normalise_text(c.keyword)]

    total = len(candidates)
    page_count = max(1, math.ceil(total / RULES_PAGE_SIZE))
    pagination = build_pagination(page, page_count, total, RULES_PAGE_SIZE)
    offset = (pagination.page - 1) * RULES_PAGE_SIZE
    shown = candidates[offset : offset + RULES_PAGE_SIZE]
    inputs = rule_store.match_inputs(session) if shown else []
    rows = [
        RuleView(
            source=c.source,
            keyword=c.keyword,
            kind=c.kind,
            category_name=c.category.name,
            colour_index=c.category.colour_index,
            matches=_matches(c, inputs),
            created_on=c.created_at.date() if c.created_at else None,
            enabled=c.enabled,
            newest=c.newest,
            rule_id=c.learned.id if c.learned is not None else None,
            starter_key=c.starter.key if c.starter is not None else None,
        )
        for c in shown
    ]
    return RuleList(rows=rows, search=search.strip(), source=chosen, pagination=pagination)


# -- editing ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LearnedRuleDetail:
    """A learned rule as the edit drawer shows it."""

    id: int
    kind: RuleKind
    value: str
    category_id: int


@dataclass(frozen=True, slots=True)
class RulePreview:
    """What saving an edited rule would do, worked out without changing anything."""

    changed: bool  # the category or the keyword differs from what is saved
    kind: RuleKind
    value: str  # the keyword as it would be saved (upper case, single-spaced)
    past_matches: int  # the transactions "Yes" would move (0 when nothing changed)


def _learned(session: Session, rule_id: int) -> LearnedRule:
    rule = rule_store.get(session, rule_id)
    if rule is None:
        raise RuleNotFoundError
    return rule


def get_learned(session: Session, rule_id: int) -> LearnedRuleDetail:
    """A learned rule to edit; ``RuleNotFoundError`` when there is none."""
    rule = _learned(session, rule_id)
    return LearnedRuleDetail(rule.id, RuleKind(rule.kind), rule.value, rule.category_id)


def _edited(
    session: Session, rule: LearnedRule, category_id: int, keyword: str
) -> tuple[RuleKind, str, bool]:
    """The kind and value an edit would save, and whether it differs from the saved rule.

    An unchanged keyword keeps its kind; a changed one becomes a ``keyword`` rule (a merchant rule
    is an exact merchant match, so new text can only mean "the description contains it").
    """
    if session.get(Category, category_id) is None:
        raise UnknownCategoryError
    check_keyword_length(keyword)
    value = normalise_text(keyword)
    if not value:
        raise RuleValueError
    kind = RuleKind(rule.kind) if value == rule.value else RuleKind.KEYWORD
    clash = rule_store.find(session, str(kind), value)
    if clash is not None and clash.id != rule.id:
        raise DuplicateRuleError(value)
    return kind, value, category_id != rule.category_id or value != rule.value


def preview_rule_edit(
    session: Session, rule_id: int, *, category_id: int, keyword: str
) -> RulePreview:
    """Check an edit and count the past transactions it would re-categorise. Changes nothing.

    The count comes from the same code ``recategorise_matching`` moves by, with the edited rule
    standing in for the saved one.
    """
    rule = _learned(session, rule_id)
    kind, value, changed = _edited(session, rule, category_id, keyword)
    matches = 0
    if changed:
        matches = len(
            _winning_ids(
                session,
                kind=kind,
                value=value,
                category_id=category_id,
                exclude_id=None,
                rule_id=rule.id,
            )
        )
    return RulePreview(changed=changed, kind=kind, value=value, past_matches=matches)


def save_rule_edit(
    session: Session, rule_id: int, *, category_id: int, keyword: str, recategorise: bool
) -> int:
    """Save an edited learned rule; how many past transactions it moved.

    ``recategorise`` is the answer to "Also re-categorise the past transactions it matches?":
    Yes moves them (as ``recategorise_matching`` does), No leaves every transaction alone. An edit
    that changes nothing saves nothing. One commit; a refused edit changes nothing.
    """
    rule = _learned(session, rule_id)
    kind, value, changed = _edited(session, rule, category_id, keyword)
    if not changed:
        return 0
    rule.kind = str(kind)
    rule.value = value
    rule.category_id = category_id
    session.flush()
    moved = 0
    if recategorise:
        moved = recategorise_matching(
            session, kind=kind, value=value, category_id=category_id, exclude_id=None
        )
    session.commit()
    logger.info("Rule edited: id %d, %d transactions moved", rule_id, moved)
    return moved


def delete_learned_rule(session: Session, rule_id: int) -> None:
    """Delete a learned rule; what it already categorised keeps its category. One commit."""
    rule_store.delete(session, _learned(session, rule_id))
    session.commit()
    logger.info("Rule deleted: id %d", rule_id)


def set_starter_enabled(session: Session, key: str, enabled: bool) -> None:
    """Turn a starter rule on or off. History is untouched; its pinned category is kept."""
    if key not in {rule.key for rule in load_starter_rules()}:
        raise RuleNotFoundError
    rule_store.set_starter(session, key, enabled=enabled)
    session.commit()
