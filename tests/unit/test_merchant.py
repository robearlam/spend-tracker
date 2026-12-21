"""Merchant normalisation (PRD Feature 4): the PRD's examples and each rule on its own."""

import pytest

from spend_tracker.domain.merchant import apply_alias, normalise_merchant


@pytest.mark.parametrize(
    ("description", "merchant"),
    [
        # The PRD's examples.
        ("SQ *EXAMPLE PROVIDORE HILLTON", "EXAMPLE PROVIDORE"),
        ("EXAMPLEGROCER 1234 SYDNEY", "EXAMPLEGROCER"),
        ("PAYPAL *EXAMPLESTREAM 4029357733", "EXAMPLESTREAM"),
        ("SQ *JOES BARBERS HILLTON", "JOES BARBERS"),
        ("SQ *JOES BARBERS NORTHTOWN", "JOES BARBERS"),
    ],
)
def test_the_prd_examples(description: str, merchant: str) -> None:
    assert normalise_merchant(description) == merchant


@pytest.mark.parametrize(
    "prefix", ["SQ *", "SQ*", "SP *", "PAYPAL *", "ZLR*", "TST*", "SMP*", "PP*", "LS "]
)
def test_each_processor_prefix_is_stripped(prefix: str) -> None:
    assert normalise_merchant(f"{prefix}EXAMPLE BAKERY") == "EXAMPLE BAKERY"


@pytest.mark.parametrize(
    ("description", "merchant"),
    [
        ("example cafe   hillton", "EXAMPLE CAFE HILLTON"),  # upper-cased, spaces collapsed
        ("FRESHWAY SUPERMARKET 3021", "FRESHWAY SUPERMARKET"),  # trailing store number
        ("METRO FUEL 0412", "METRO FUEL"),
        ("EXAMPLE HARDWARE #88 NORTHTOWN", "EXAMPLE HARDWARE"),  # number and location go
        ("EXAMPLE CAFE HILLTON NSW", "EXAMPLE CAFE"),  # state code and suburb
        ("EXAMPLE FUEL AU", "EXAMPLE FUEL"),  # country code, short name kept whole
        ("ONLINE MARKETPLACE AU", "ONLINE MARKETPLACE"),
        ("EXAMPLE SUPERMARKET NORTHTOWN", "EXAMPLE SUPERMARKET NORTHTOWN"),  # no prefix: kept
        ("PAYMENT - THANK YOU", "PAYMENT - THANK YOU"),
        ("STREAMBOX.COM", "STREAMBOX.COM"),
        ("7-ELEVEN 1234", "7-ELEVEN"),  # a digit inside a name is not a number token
    ],
)
def test_location_and_reference_rules(description: str, merchant: str) -> None:
    assert normalise_merchant(description) == merchant


def test_a_leading_number_is_part_of_the_name() -> None:
    assert normalise_merchant("1300 EXAMPLE PLUMBING") == "1300 EXAMPLE PLUMBING"


def test_a_prefixed_name_of_two_words_keeps_both() -> None:
    assert normalise_merchant("SQ *BLUE BIRD") == "BLUE BIRD"


@pytest.mark.parametrize("description", ["", "   ", "***", "- -"])
def test_empty_and_punctuation_only_input_never_raises(description: str) -> None:
    result = normalise_merchant(description)
    assert result == " ".join(description.upper().split())


def test_a_prefix_alone_falls_back_to_the_cleaned_description() -> None:
    assert normalise_merchant("SQ *") == "SQ *"


def test_an_alias_chain_is_followed_to_its_end() -> None:
    aliases = {"AAA": "Bbb", "BBB": "Ccc"}
    assert apply_alias("aaa", aliases) == "Ccc"
    assert apply_alias("Bbb", aliases) == "Ccc"
    assert apply_alias("Ccc", aliases) == "Ccc"


def test_an_alias_cycle_stops_instead_of_looping() -> None:
    aliases = {"AAA": "Bbb", "BBB": "Aaa"}
    assert apply_alias("AAA", aliases) in {"Aaa", "Bbb"}
    assert apply_alias("BBB", aliases) in {"Aaa", "Bbb"}


def test_an_alias_to_itself_changes_nothing_further() -> None:
    assert apply_alias("Aaa", {"AAA": "AAA"}) == "AAA"
