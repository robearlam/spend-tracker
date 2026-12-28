"""PRD 007: "Changes in regular spending" lists regular merchants only (ADR-016)."""

import pytest

from tests.support.builders import (
    BISTRO,
    CAFE,
    DINER,
    REPORTING_ROWS,
    REPORTING_TAUGHT,
    Builders,
    Row,
)
from tests.support.site import Mover, Site

HEADING = "Changes in regular spending"
NOTHING = "No changes in your regular spending"
HOTEL = "EXAMPLE HOTEL"
NOVEMBER = "/reporting?month=2026-11"


def _seed(site: Site, builders: Builders, *extra: Row, teach: dict[str, str] | None = None) -> None:
    site.start()
    builders.import_rows([*REPORTING_ROWS, *extra], teach={**REPORTING_TAUGHT, **(teach or {})})


def _amounts(movers: list[Mover]) -> list[tuple[str, str, str]]:
    return [(mover.name, mover.before, mover.now) for mover in movers]


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_only_regular_merchants_that_rose_are_listed(site: Site, builders: Builders) -> None:
    """PRD 007: November 2026 -> EXAMPLE DINER up $120.00 ($100.00 to $220.00) and EXAMPLE CAFE
    up $10.00 ($50.00 to $60.00). EXAMPLE BISTRO and WOOLWORTHS aren't listed. Nothing fell. No
    row is marked `New`."""
    _seed(site, builders)

    report = site.report(NOVEMBER)

    assert f"{HEADING} from October 2026" in report.text
    assert _amounts(report.risen) == [
        (DINER, "$100.00", "$220.00"),
        (CAFE, "$50.00", "$60.00"),
    ]
    assert [mover.change for mover in report.risen] == ["up $120.00", "up $10.00"]
    assert report.fallen == []
    assert "Nothing fell" in report.text
    assert all("New" not in mover.text for mover in report.risen)
    assert report.no_regular_changes == ""
    assert BISTRO in [purchase.description for purchase in report.biggest]


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_regular_changes_are_hidden_with_nothing_to_compare(
    site: Site, builders: Builders
) -> None:
    """PRD 007: Year 2026 -> the panel isn't shown (no earlier data to compare); a later month
    shows what fell."""
    _seed(site, builders)

    year = site.report("/reporting?year=2026")

    assert HEADING not in year.text
    assert year.no_regular_changes == ""
    assert HEADING in site.report(NOVEMBER).text

    builders.import_rows([("2026-12-05", DINER, "30.00")])
    fallen = site.report("/reporting?month=2026-12").fallen
    assert fallen[0].name.upper().startswith("WOOLWORTHS")
    assert fallen[1].name == DINER


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_a_one_off_in_the_previous_month_has_not_fallen(site: Site, builders: Builders) -> None:
    """PRD 007: add EXAMPLE HOTEL $900.00 on 15/10/2026 only -> November 2026 still lists only the
    diner and the cafe: the hotel isn't under `Spending down`."""
    _seed(
        site,
        builders,
        ("2026-10-15", HOTEL, "900.00"),
        teach={HOTEL: "Travel & Holidays"},
    )

    report = site.report(NOVEMBER)

    assert [mover.name for mover in report.risen] == [DINER, CAFE]
    assert report.fallen == []


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_a_regular_merchant_with_less_or_no_spend_has_fallen(
    site: Site, builders: Builders
) -> None:
    """PRD 007: December 2026, one WOOLWORTHS purchase of $150.00 and none at the diner ->
    `Spending down` lists EXAMPLE DINER $220.00 to $0.00, EXAMPLE CAFE down $60.00 and WOOLWORTHS
    down $50.00 ($200.00 to $150.00)."""
    _seed(site, builders, ("2026-12-05", "WOOLWORTHS 1234 SYDNEY", "150.00"))

    report = site.report("/reporting?month=2026-12")

    diner, cafe, woolworths = report.fallen
    assert (diner.name, diner.before, diner.now) == (DINER, "$220.00", "$0.00")
    assert diner.change == "down $220.00"
    assert (cafe.name, cafe.change) == (CAFE, "down $60.00")
    assert woolworths.name.upper().startswith("WOOLWORTHS")
    assert (woolworths.before, woolworths.now) == ("$200.00", "$150.00")
    assert woolworths.change == "down $50.00"
    assert report.risen == []


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_two_months_of_purchases_is_not_yet_regular(site: Site, builders: Builders) -> None:
    """PRD 007: September 2026 -> `No changes in your regular spending`: the diner, the cafe and
    Woolworths each have purchases in only two months."""
    _seed(site, builders)

    report = site.report("/reporting?month=2026-09")

    assert HEADING in report.text
    assert report.no_regular_changes == NOTHING
    assert report.risen == report.fallen == []
    assert "Spending up" not in report.text
    assert "Spending down" not in report.text


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_regular_merchants_that_did_not_change_say_so(site: Site, builders: Builders) -> None:
    """PRD 007: October 2026 -> the diner, the cafe and Woolworths are regular but none changed
    from September -> `No changes in your regular spending`."""
    _seed(site, builders)

    report = site.report("/reporting?month=2026-10")

    assert HEADING in report.text
    assert report.no_regular_changes == NOTHING
    assert report.risen == report.fallen == []


@pytest.mark.skip(reason="pending: T056 regular spending")
def test_f12_a_week_compares_regular_spending_with_the_week_before(
    site: Site, builders: Builders
) -> None:
    """PRD 007: week 09/11/2026 - 15/11/2026 -> EXAMPLE DINER up $220.00 ($0.00 to $220.00) and
    EXAMPLE CAFE up $60.00, with no `New` marker; WOOLWORTHS down $200.00 ($200.00 to $0.00)."""
    _seed(site, builders)

    report = site.report("/reporting?week=2026-11-09")

    assert report.label == "09/11/2026 \u2013 15/11/2026"
    assert _amounts(report.risen) == [(DINER, "$0.00", "$220.00"), (CAFE, "$0.00", "$60.00")]
    assert [mover.change for mover in report.risen] == ["up $220.00", "up $60.00"]
    assert all("New" not in mover.text for mover in report.risen)
    [woolworths] = report.fallen
    assert woolworths.name.upper().startswith("WOOLWORTHS")
    assert (woolworths.before, woolworths.now) == ("$200.00", "$0.00")
    assert woolworths.change == "down $200.00"
