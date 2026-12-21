"""The categoriser: precedence, whole-word starter matching and learned rule kinds."""

import pytest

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

GROCERIES, SUBSCRIPTIONS, FUN, TRANSPORT, EATING = 1, 2, 3, 4, 5


def _starter(keyword: str, category_id: int, *, enabled: bool = True) -> StarterRuleSpec:
    return StarterRuleSpec(
        key=keyword.lower().replace(" ", "_"),
        keyword=keyword,
        category_id=category_id,
        enabled=enabled,
    )


def _merchant_rule(rule_id: int, value: str, category_id: int) -> LearnedRuleSpec:
    return LearnedRuleSpec(rule_id, RuleKind.MERCHANT, value, category_id)


def _keyword_rule(rule_id: int, value: str, category_id: int) -> LearnedRuleSpec:
    return LearnedRuleSpec(rule_id, RuleKind.KEYWORD, value, category_id)


@pytest.mark.parametrize(
    ("description", "matches"),
    [
        ("ORCHARD.COM/BILL", True),
        ("ORCHARD", True),
        ("PAYMENT TO ORCHARD SYDNEY", True),
        ("PINEORCHARD CAFE", False),
        ("ORCHARDS AND PEARS", False),
        ("orchard.com/bill", True),
        ("EXAMPLE  ORCHARD   STORE", True),
        ("ORCHARD2 STORE", False),
    ],
)
def test_starter_keywords_match_whole_words_only(description: str, matches: bool) -> None:
    assert matches_starter(_starter("ORCHARD", SUBSCRIPTIONS), description) is matches


def test_starter_keywords_with_punctuation_match() -> None:
    assert matches_starter(_starter("EXAMPLEPLUS+", SUBSCRIPTIONS), "EXAMPLEPLUS+ SUBSCRIPTION")
    assert matches_starter(_starter("JOE'S DINER", EATING), "JOE'S DINER 1234")
    assert not matches_starter(_starter("JOE'S DINER", EATING), "JOES DINER 1234")


def test_a_starter_rule_sets_the_category_and_says_so() -> None:
    match = categorise(
        "EXAMPLE GROCER 1234 SYDNEY",
        "EXAMPLE GROCER",
        [],
        [_starter("EXAMPLE GROCER", GROCERIES)],
    )
    assert match is not None
    assert (match.category_id, match.categorised_by) == (GROCERIES, CategorisedBy.STARTER)


def test_no_matching_rule_gives_none() -> None:
    assert (
        categorise("EXAMPLE CAFE", "EXAMPLE CAFE", [], [_starter("ORCHARD", SUBSCRIPTIONS)]) is None
    )


def test_a_learned_rule_beats_a_longer_starter_rule() -> None:
    learned = [_keyword_rule(1, "EXAM", FUN)]
    starter = [_starter("EXAMPLESTREAM", SUBSCRIPTIONS)]
    match = categorise("EXAMPLESTREAM.COM", "EXAMPLESTREAM.COM", learned, starter)
    assert match is not None
    assert (match.category_id, match.categorised_by) == (FUN, CategorisedBy.LEARNED)


def test_within_the_starter_tier_the_longest_keyword_wins() -> None:
    starter = [_starter("EXAMPLE RIDES", TRANSPORT), _starter("EXAMPLE RIDES FOOD", EATING)]
    match = categorise("EXAMPLE RIDES FOOD HILLTON", "EXAMPLE RIDES FOOD HILLTON", [], starter)
    assert match is not None
    assert match.category_id == EATING


def test_within_the_learned_tier_the_longest_keyword_wins() -> None:
    learned = [_keyword_rule(1, "JOES", FUN), _keyword_rule(2, "JOES BARBERS", GROCERIES)]
    match = categorise("SQ *JOES BARBERS HILLTON", "JOES BARBERS", learned, [])
    assert match is not None
    assert match.category_id == GROCERIES


def test_equal_length_starter_keywords_go_to_the_first_in_file_order() -> None:
    starter = [_starter("ABCD", GROCERIES), _starter("WXYZ", FUN)]
    match = categorise("ABCD WXYZ", "ABCD WXYZ", [], starter)
    assert match is not None
    assert match.category_id == GROCERIES


def test_equal_length_learned_rules_prefer_a_merchant_rule_then_the_lowest_id() -> None:
    both = [_keyword_rule(1, "CAFE ONE", FUN), _merchant_rule(2, "CAFE ONE", GROCERIES)]
    match = categorise("CAFE ONE", "CAFE ONE", both, [])
    assert match is not None
    assert match.category_id == GROCERIES

    two_keywords = [_keyword_rule(7, "CAFE ONE", FUN), _keyword_rule(3, "CAFE TWO", EATING)]
    match = categorise("CAFE ONE CAFE TWO", "X", two_keywords, [])
    assert match is not None
    assert match.category_id == EATING  # lowest id of the two


def test_a_merchant_rule_needs_the_whole_merchant_but_a_keyword_rule_only_a_part() -> None:
    merchant = _merchant_rule(1, "JOES BARBERS", FUN)
    keyword = _keyword_rule(2, "JOES BARBERS", FUN)
    assert matches_learned(merchant, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    assert not matches_learned(merchant, "SQ *JOES BARBERS HILLTON", "JOES BARBERS HILLTON")
    assert matches_learned(keyword, "SQ *JOES BARBERS HILLTON", "JOES BARBERS HILLTON")
    assert not matches_learned(keyword, "SQ *JOES BAR HILLTON", "JOES BAR")


def test_learned_rules_ignore_case_and_repeated_spaces() -> None:
    merchant = _merchant_rule(1, "joes   barbers", FUN)
    keyword = _keyword_rule(2, "Joes  Barbers", FUN)
    assert matches_learned(merchant, "x", "JOES BARBERS")
    assert matches_learned(keyword, "sq *joes    barbers hillton", "other")


def test_disabled_starter_rules_are_skipped() -> None:
    starter = [_starter("EXAMPLESTREAM", SUBSCRIPTIONS, enabled=False)]
    assert categorise("EXAMPLESTREAM.COM", "EXAMPLESTREAM.COM", [], starter) is None


def test_a_repayment_is_never_categorised() -> None:
    starter = [_starter("PAYMENT", FUN)]
    assert (
        categorise("PAYMENT - THANK YOU", "PAYMENT - THANK YOU", [], starter, repayment=True)
        is None
    )


def test_normalise_text_uppercases_and_collapses_spaces() -> None:
    assert normalise_text("  sq  *Joes   barbers ") == "SQ *JOES BARBERS"
