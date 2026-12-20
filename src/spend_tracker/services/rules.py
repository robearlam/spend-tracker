"""Rules: categorise transactions, learn a rule from a hand-made choice, list the rules.

The pure matching lives in ``domain/categorisation.py``; this module builds its inputs from the
database. Nothing here commits: each caller is one unit of work and commits once.
"""

import datetime as dt
import logging
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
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
from spend_tracker.domain.starter_rules import StarterRule, load_starter_rules
from spend_tracker.domain.thresholds import RULES_PAGE_SIZE
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services.paging import Pagination, build_pagination
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)

MAX_RULE_VALUE_LENGTH = 255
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
            category, by = self._other, CategorisedBy.NONE
        else:
            category, by = self._categories[match.category_id], match.categorised_by
        return Assignment(category.id, category.name, category.colour_index, by)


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
    merchant_value = normalise_text(merchant)[:MAX_RULE_VALUE_LENGTH]
    keyword_value = normalise_text(keyword)[:MAX_RULE_VALUE_LENGTH]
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


def recategorise_matching(
    session: Session, *, kind: RuleKind, value: str, category_id: int, exclude_id: int | None
) -> int:
    """Move the other transactions a rule matches into its category; how many moved.

    Skips the excluded id, repayments, anything the user categorised by hand, and anything
    reviewed that is no longer in Other. Does not commit (T011 and T012 share this step).
    """
    other_id = session.scalars(select(Category.id).where(Category.is_other)).one()
    return transaction_queries.recategorise(
        session,
        kind=str(kind),
        value=value,
        category_id=category_id,
        other_id=other_id,
        exclude_id=exclude_id,
    )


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
        )
        for c in shown
    ]
    return RuleList(rows=rows, search=search.strip(), source=chosen, pagination=pagination)
