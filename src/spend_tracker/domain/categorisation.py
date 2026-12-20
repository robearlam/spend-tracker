"""The categoriser: which category a transaction goes into (PRD Feature 4).

Pure functions over rule specs the service builds from the database. The order of precedence:

1. a learned rule beats every starter rule, whatever the keyword lengths;
2. within a tier the longest keyword wins;
3. ties go to a merchant-kind learned rule, then the lowest id (learned) or file order (starter).

Starter keywords match whole words only (``APPLE`` matches ``APPLE.COM/BILL`` but not
``PINEAPPLE CAFE``). A learned ``merchant`` rule matches when the transaction's merchant equals its
value; a learned ``keyword`` rule when the description contains it. Both ignore case and repeated
spaces.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class RuleKind(StrEnum):
    MERCHANT = "merchant"
    KEYWORD = "keyword"


class CategorisedBy(StrEnum):
    STARTER = "starter"
    LEARNED = "learned"
    USER = "user"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class LearnedRuleSpec:
    id: int
    kind: RuleKind
    value: str
    category_id: int


@dataclass(frozen=True, slots=True)
class StarterRuleSpec:
    key: str
    keyword: str
    category_id: int
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class RuleMatch:
    category_id: int
    categorised_by: CategorisedBy
    rule_ref: str  # "learned:<id>" or "starter:<key>"


def normalise_text(text: str) -> str:
    """Upper-case with runs of whitespace collapsed to one space."""
    return " ".join(text.upper().split())


def matches_learned(spec: LearnedRuleSpec, description: str, merchant: str) -> bool:
    value = normalise_text(spec.value)
    if not value:
        return False
    if spec.kind == RuleKind.MERCHANT:
        return normalise_text(merchant) == value
    return value in normalise_text(description)


def matches_starter(spec: StarterRuleSpec, description: str) -> bool:
    """Whole-word match of the keyword inside the description."""
    keyword = normalise_text(spec.keyword)
    if not keyword:
        return False
    pattern = rf"(?<![A-Z0-9]){re.escape(keyword)}(?![A-Z0-9])"
    return re.search(pattern, normalise_text(description)) is not None


def categorise(
    description: str,
    merchant: str,
    learned: Sequence[LearnedRuleSpec],
    starter: Sequence[StarterRuleSpec],
    *,
    repayment: bool = False,
) -> RuleMatch | None:
    """The rule that decides the category, or None when no rule applies.

    ``starter`` is in file order (it breaks ties). A repayment is money paid to the card, not
    spending, so it is never categorised.
    """
    if repayment:
        return None

    learned_hits = [spec for spec in learned if matches_learned(spec, description, merchant)]
    if learned_hits:
        best = max(
            learned_hits,
            key=lambda spec: (
                len(normalise_text(spec.value)),
                spec.kind == RuleKind.MERCHANT,
                -spec.id,
            ),
        )
        return RuleMatch(best.category_id, CategorisedBy.LEARNED, f"learned:{best.id}")

    starter_hits = [
        (position, spec)
        for position, spec in enumerate(starter)
        if spec.enabled and matches_starter(spec, description)
    ]
    if starter_hits:
        _, best_starter = max(
            starter_hits, key=lambda hit: (len(normalise_text(hit[1].keyword)), -hit[0])
        )
        return RuleMatch(
            best_starter.category_id, CategorisedBy.STARTER, f"starter:{best_starter.key}"
        )
    return None
