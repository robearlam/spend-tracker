"""The Review page in a real browser: the rule offer, Mark reviewed with Undo, the badge and the
"That item no longer exists" toast. Console errors (CSP violations included) fail the test."""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, expect
from sqlalchemy import delete

from spend_tracker.db.models import Flag, Transaction
from tests.fakes.clock import FakeClock
from tests.support.browser import log_in_existing
from tests.support.builders import Builders, Row
from tests.support.site import Site

pytestmark = pytest.mark.browser


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(
        [
            ("2026-11-28", "ACME WIDGETS PTY", "45.00"),
            ("2026-11-27", "GADGET HUT 77", "12.50"),
            ("2026-11-26", "BOLT AND NUT CO", "8.20"),
        ]
    )


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def _card(page: Page, description: str) -> Locator:
    return page.get_by_role("article").filter(has_text=description)


def test_changing_the_category_reveals_the_rule_offer_and_unticking_makes_no_rule(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    card = _card(page, "ACME WIDGETS PTY")
    offer = card.get_by_label("Merchant or keyword to match")
    expect(offer).to_be_hidden()

    card.get_by_label("Category").select_option(label="Shopping")

    expect(offer).to_be_visible()
    expect(offer).to_have_value("ACME WIDGETS PTY")
    expect(card.get_by_text("Shopping", exact=True).last).to_be_visible()
    expect(card.get_by_text("Untick for Just this once", exact=False)).to_be_visible()
    card.get_by_role("checkbox").uncheck()
    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_role("article")).to_have_count(2)
    expect(page.get_by_role("status").get_by_text("Marked reviewed")).to_be_visible()
    page.goto("/categories")
    expect(page.get_by_text("ACME WIDGETS PTY", exact=True)).to_have_count(0)
    assert problems == []


def test_mark_reviewed_removes_the_card_updates_the_badge_and_undo_brings_it_back(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    expect(page.get_by_role("article")).to_have_count(3)
    expect(page.get_by_test_id("to-review-count")).to_have_text("3")

    card = _card(page, "GADGET HUT 77")
    card.get_by_label("Note (optional)").fill("birthday present")
    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_role("article")).to_have_count(2)
    expect(page.get_by_test_id("to-review-count")).to_have_text("2")
    expect(page.get_by_test_id("review-count").first).to_have_text("2")
    toast = page.get_by_role("status")
    expect(toast).to_contain_text("Marked reviewed")
    expect(toast).to_contain_text('GADGET HUT 77, $12.50, note "birthday present"')

    toast.get_by_role("button", name="Undo").click()

    expect(page.get_by_role("article")).to_have_count(3)
    expect(page.get_by_test_id("to-review-count")).to_have_text("3")
    expect(page.get_by_test_id("review-count").first).to_have_text("3")
    expect(_card(page, "GADGET HUT 77").get_by_label("Note (optional)")).to_have_value(
        "birthday present"
    )
    assert problems == []


def test_reviewing_the_last_card_shows_the_empty_state_and_clears_the_badge(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")

    for description in ("ACME WIDGETS PTY", "GADGET HUT 77", "BOLT AND NUT CO"):
        _card(page, description).get_by_role("button", name="Mark reviewed").click()
        expect(_card(page, description)).to_have_count(0)

    expect(page.get_by_text("All caught up")).to_be_visible()
    expect(page.get_by_test_id("review-count")).to_have_count(0)
    expect(page.get_by_test_id("to-review-count")).to_have_text("0")
    assert problems == []


def _import(live_app: FastAPI, tmp_path: Path, rows: list[Row]) -> Site:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(rows)
    return site


def test_always_categorise_removes_a_sibling_card_without_a_reload(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(
        live_app,
        tmp_path,
        [
            ("2026-11-28", "ACME WIDGETS PTY", "45.00"),
            ("2026-11-27", "ACME WIDGETS DEPOT", "12.50"),
            ("2026-11-26", "BOLT AND NUT CO", "8.20"),
        ],
    )
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    expect(page.get_by_role("article")).to_have_count(3)

    card = _card(page, "ACME WIDGETS PTY")
    card.get_by_label("Category").select_option(label="Shopping")
    card.get_by_label("Merchant or keyword to match").fill("ACME")
    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_test_id("to-review-count")).to_have_text("1")
    expect(page.get_by_test_id("review-count").first).to_have_text("1")
    assert problems == []


GROUP_ROWS: list[Row] = [
    ("2026-11-28", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-27", "ACME WIDGETS PTY", "12.50"),
    ("2026-11-26", "BOLT AND NUT CO", "8.20"),
]


def _flag_again(live_app: FastAPI, ids: list[int]) -> None:
    with live_app.state.session_factory() as session:
        for id_ in ids:
            session.add(
                Flag(
                    transaction_id=id_,
                    code="new_merchant",
                    params={"threshold_minor": 15000},
                    created_at=FakeClock().now(),
                )
            )
        session.commit()


def test_a_group_of_mixed_categories_offers_a_rule_only_once_one_is_chosen(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    site = _import(live_app, tmp_path, GROUP_ROWS)
    # A second reason on each, so the hand edit below (which sweeps "couldn't categorise") leaves
    # both listed.
    _flag_again(live_app, [int(row.id) for row in site.review_items()])
    site.edit_transaction(
        next(row for row in site.transactions() if row.amount == "$45.00"),
        category="Shopping",
        just_this_once=True,
    )
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    group = _card(page, "ACME WIDGETS PTY")
    offer = group.get_by_label("Merchant or keyword to match")
    dot = group.locator("[data-category-dot]")
    expect(offer).to_be_hidden()
    expect(dot).not_to_have_class(re.compile(r"\bcat-\d+\b"))

    group.get_by_label("Category").select_option(label="Groceries")
    expect(offer).to_be_visible()
    expect(dot).to_have_class(re.compile(r"\bcat-\d+\b"))

    group.get_by_label("Category").select_option(label="Keep current categories")
    expect(offer).to_be_hidden()
    expect(dot).not_to_have_class(re.compile(r"\bcat-\d+\b"))
    assert problems == []


@pytest.mark.parametrize("width", [1280, 390])
def test_marking_a_group_reviewed_removes_it_and_the_toast_undo_brings_it_back(
    page: Page, live_app: FastAPI, tmp_path: Path, width: int
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    page.set_viewport_size({"width": width, "height": 900})
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    expect(page.get_by_role("article")).to_have_count(2)
    expect(page.get_by_test_id("review-count").first).to_have_text("3")

    _card(page, "ACME WIDGETS PTY").get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_test_id("to-review-count")).to_have_text("1")
    expect(page.get_by_test_id("review-count").first).to_have_text("1")
    toast = page.get_by_test_id("toast")
    expect(toast).to_contain_text("ACME WIDGETS PTY, 2 transactions, $57.50")
    assert page.evaluate("document.documentElement.scrollWidth") <= width

    toast.get_by_role("button", name="Undo").click()

    expect(page.get_by_role("article")).to_have_count(2)
    expect(page.get_by_test_id("review-group")).to_have_count(1)
    expect(page.get_by_test_id("to-review-count")).to_have_text("3")
    expect(page.get_by_test_id("review-count").first).to_have_text("3")
    assert problems == []


def test_a_group_that_shrinks_to_one_is_replaced_in_place(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    site = _import(
        live_app,
        tmp_path,
        [
            ("2026-11-28", "ACME WIDGETS DEPOT", "45.00"),
            ("2026-11-27", "ACME WIDGETS PTY", "12.50"),
            ("2026-11-26", "ACME WIDGETS PTY", "8.20"),
        ],
    )
    rows = [row for row in site.review_items() if row.description == "ACME WIDGETS PTY"]
    _flag_again(live_app, [int(rows[0].id)])  # one of the pair has a second reason
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    expect(page.get_by_test_id("review-group")).to_have_count(1)

    card = _card(page, "ACME WIDGETS DEPOT")
    card.get_by_label("Category").select_option(label="Shopping")
    card.get_by_label("Merchant or keyword to match").fill("ACME")
    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_test_id("review-group")).to_have_count(0)
    expect(page.get_by_test_id("review-card")).to_have_count(1)
    expect(page.get_by_test_id("review-card")).to_contain_text("ACME WIDGETS PTY")
    assert problems == []


def test_a_refused_group_save_shows_its_message(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    log_in_existing(page)
    page.goto("/review")
    group = _card(page, "ACME WIDGETS PTY")
    group.get_by_label("Category").select_option(label="Shopping")
    group.get_by_label("Merchant or keyword to match").evaluate(
        "(input) => { input.removeAttribute('maxlength'); input.value = 'K'.repeat(256); }"
    )

    group.get_by_role("button", name="Mark reviewed").click()

    expect(group.get_by_text("255 characters", exact=False)).to_be_visible()
    expect(page.get_by_role("article")).to_have_count(2)


def test_a_group_fits_a_phone_screen(page: Page, live_app: FastAPI, tmp_path: Path) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    page.set_viewport_size({"width": 390, "height": 900})
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")

    rows = page.get_by_test_id("review-group-row")
    expect(rows).to_have_count(2)
    expect(rows.first).to_be_visible()
    expect(rows.last).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert problems == []


def test_hiding_one_row_reshapes_the_group_and_undo_brings_it_back(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    note = _card(page, "BOLT AND NUT CO").get_by_label("Note (optional)")
    note.fill("typed but not saved")
    rows = page.get_by_test_id("review-group-row")

    rows.filter(has_text="$45.00").get_by_role("button", name="Hide").click()

    expect(page.get_by_test_id("review-group")).to_have_count(0)
    expect(page.get_by_test_id("review-card")).to_have_count(2)
    expect(page.get_by_test_id("to-review-count")).to_have_text("2")
    expect(page.get_by_test_id("review-count").first).to_have_text("2")
    expect(note).to_have_value("typed but not saved")
    toast = page.get_by_test_id("toast")
    expect(toast).to_contain_text("Hidden · ACME WIDGETS PTY, $45.00")

    toast.get_by_role("button", name="Undo").click()

    expect(page.get_by_test_id("review-group")).to_have_count(1)
    expect(rows).to_have_count(2)
    expect(page.get_by_test_id("to-review-count")).to_have_text("3")
    assert problems == []


def test_the_hide_buttons_work_on_a_phone(page: Page, live_app: FastAPI, tmp_path: Path) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    page.set_viewport_size({"width": 390, "height": 900})
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")

    buttons = page.get_by_role("button", name=re.compile(r"^Hide\b"))
    expect(buttons).to_have_count(4)
    for button in buttons.all():
        box = button.bounding_box()
        assert box is not None
        assert box["height"] >= 44
        assert box["width"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth") <= 390

    page.get_by_role("button", name="Hide all", exact=True).click()

    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_test_id("toast")).to_contain_text(
        "Hidden · ACME WIDGETS PTY, 2 transactions, $57.50"
    )
    _card(page, "BOLT AND NUT CO").get_by_role("button", name="Hide", exact=True).click()
    expect(page.get_by_text("All caught up")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert problems == []


def test_a_toast_fades_after_eight_seconds(page: Page, live_app: FastAPI, tmp_path: Path) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/review")
    page.clock.install()

    _card(page, "ACME WIDGETS PTY").get_by_role("button", name="Mark reviewed").click()
    toast = page.get_by_test_id("toast")
    expect(toast).to_be_visible()

    page.clock.run_for(9000)

    expect(toast).to_have_count(0)


def test_a_card_that_is_gone_shows_the_no_longer_exists_toast(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/review")
    with live_app.state.session_factory() as session:
        session.execute(
            delete(Transaction).where(Transaction.original_description == "GADGET HUT 77")
        )
        session.commit()

    _card(page, "GADGET HUT 77").get_by_role("button", name="Mark reviewed").click()

    expect(page.get_by_role("status")).to_contain_text(
        "That item no longer exists. Reload the page."
    )
    expect(_card(page, "GADGET HUT 77")).to_have_count(1)  # nothing was swapped
