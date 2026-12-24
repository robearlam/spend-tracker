"""The Review page in a real browser: the rule offer, Mark reviewed with Undo, the badge and the
"That item no longer exists" toast. Console errors (CSP violations included) fail the test."""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, Route, expect
from sqlalchemy import delete, update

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


def test_deleting_one_row_of_a_group_reshapes_it_in_place(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    note = _card(page, "BOLT AND NUT CO").get_by_label("Note (optional)")
    note.fill("typed but not saved")
    row = page.get_by_test_id("review-group-row").filter(has_text="$45.00")

    row.get_by_test_id("review-delete").click()
    page.get_by_role("dialog").get_by_role("button", name="Delete").click()

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.get_by_test_id("review-group")).to_have_count(0)
    expect(page.get_by_test_id("review-card")).to_have_count(2)
    expect(page.get_by_test_id("to-review-count")).to_have_text("2")
    expect(page.get_by_test_id("review-count").first).to_have_text("2")
    expect(page.get_by_test_id("toast")).to_contain_text("Deleted · ACME WIDGETS PTY, $45.00")
    expect(note).to_have_value("typed but not saved")
    assert problems == []


@pytest.mark.parametrize("how", ["cancel", "escape"])
def test_leaving_the_delete_question_returns_focus_to_its_button(
    page: Page, live_app: FastAPI, tmp_path: Path, how: str
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    button = page.get_by_test_id("review-delete-all")
    dialog = page.get_by_role("dialog")
    button.click()
    expect(dialog).to_be_visible()

    if how == "cancel":
        dialog.get_by_role("link", name="Cancel").click()
    else:
        page.keyboard.press("Escape")

    expect(dialog).to_have_count(0)
    expect(button).to_be_focused()
    expect(page.get_by_role("article")).to_have_count(2)
    assert problems == []


def test_a_delete_of_something_gone_closes_the_question(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/review")
    _card(page, "GADGET HUT 77").get_by_test_id("review-delete").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    with live_app.state.session_factory() as session:
        session.execute(
            delete(Transaction).where(Transaction.original_description == "GADGET HUT 77")
        )
        session.commit()

    page.get_by_role("dialog").get_by_role("button", name="Delete").click()

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.get_by_role("status")).to_contain_text("That item no longer exists.")


def test_the_delete_buttons_work_on_a_dark_phone(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, GROUP_ROWS)
    page.set_viewport_size({"width": 390, "height": 900})
    page.emulate_media(color_scheme="dark")
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")

    buttons = page.get_by_role("button", name=re.compile(r"^Delete\b"))
    expect(buttons).to_have_count(4)
    for button in buttons.all():
        box = button.bounding_box()
        assert box is not None
        assert box["height"] >= 44
        assert box["width"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth") <= 390

    page.get_by_role("button", name="Delete all", exact=True).click()
    page.get_by_role("dialog").get_by_role("button", name="Delete").click()

    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_test_id("toast")).to_contain_text(
        "Deleted · ACME WIDGETS PTY, 2 transactions, $57.50"
    )
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert problems == []


CARDS = '[data-testid="review-card"], [data-testid="review-group"]'
# Fifty recent shops fill the first load; the rows of a test decide what comes after.
_LETTERS = [f"{first}{letter}" for first in "QZ" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]


def _shops(count: int, name: str = "EXAMPLE SHOP") -> list[Row]:
    return [("2026-11-20", f"{name} {suffix}", "9.00") for suffix in _LETTERS[:count]]


def _scroll_to_end(page: Page) -> None:
    page.get_by_test_id("review-more").scroll_into_view_if_needed()


def test_the_next_cards_load_by_themselves_without_a_console_error(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, [*_shops(50), ("2026-11-01", "EXAMPLE STALL", "8.00")])
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    expect(page.locator(CARDS)).to_have_count(50)

    _scroll_to_end(page)

    expect(page.locator(CARDS)).to_have_count(51)
    expect(page.get_by_test_id("review-more")).to_have_count(0)
    expect(page.get_by_test_id("reload-note")).to_be_hidden()
    assert problems == []


def test_a_list_made_short_by_saves_loads_without_a_scroll(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, [*_shops(50, "ACME WIDGETS"), ("2026-11-01", "BOLT", "8.00")])
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    card = page.locator(CARDS).first
    card.get_by_label("Category").select_option(label="Shopping")
    card.get_by_label("Merchant or keyword to match").fill("ACME")

    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.locator(CARDS)).to_have_count(1)
    expect(page.locator(CARDS)).to_contain_text("BOLT")
    expect(page.get_by_test_id("reload-note")).to_be_hidden()
    assert problems == []


def test_a_group_sent_again_is_dropped_and_the_typed_note_stays(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(
        live_app,
        tmp_path,
        [
            *_shops(49),
            ("2026-11-10", "ACME WIDGETS PTY", "45.00"),
            ("2026-11-05", "ACME WIDGETS PTY", "12.50"),
            ("2026-11-04", "ACME WIDGETS PTY", "3.00"),
            ("2026-11-08", "BOLT AND NUT CO", "8.20"),
        ],
    )
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    group = page.get_by_test_id("review-group")
    # Hidden without scrolling to it, which would start the load first. The hide re-renders the
    # group, so the note is typed after it.
    group.locator("li").filter(has_text="$45.00").get_by_role("button", name="Hide").dispatch_event(
        "click"
    )
    expect(group.get_by_test_id("review-group-row")).to_have_count(2)
    group.get_by_label("Note (optional)").evaluate("(input) => { input.value = 'typed'; }")

    _scroll_to_end(page)

    expect(page.locator(CARDS)).to_have_count(51)
    expect(page.get_by_test_id("review-more")).to_have_count(0)
    expect(group).to_have_count(1)
    expect(group.get_by_label("Note (optional)")).to_have_value("typed")
    assert problems == []


def test_a_rule_reaching_cards_not_yet_loaded_neither_errors_nor_jumps(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(
        live_app,
        tmp_path,
        [
            *_shops(30, "EXAMPLE SHOP"),
            *_shops(20, "ACME WIDGETS"),
            ("2026-11-02", "ACME WIDGETS DEPOT", "45.00"),
            ("2026-11-01", "BOLT AND NUT CO", "8.20"),
        ],
    )
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/review")
    # Held back, so the last cards are still to come when the save is answered.
    held: list[Route] = []
    page.route(re.compile(r"/review\?page=2"), held.append)
    other = page.locator(CARDS).filter(has_text="EXAMPLE SHOP").first
    other.get_by_label("Note (optional)").fill("keep me")
    card = page.locator(CARDS).filter(has_text="ACME WIDGETS").first
    card.get_by_label("Category").select_option(label="Shopping")
    card.get_by_label("Merchant or keyword to match").fill("ACME")
    card.scroll_into_view_if_needed()
    before = page.evaluate("window.scrollY")

    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.locator(CARDS)).to_have_count(30)
    expect(page.get_by_test_id("to-review-count")).to_have_text("31")
    expect(other.get_by_label("Note (optional)")).to_have_value("keep me")
    assert before > 0
    assert page.evaluate("window.scrollY") > 0
    assert problems == []


@pytest.mark.parametrize("unloaded_left", [True, False])
def test_the_reload_note_shows_only_when_nothing_else_brings_the_rest(
    page: Page, live_app: FastAPI, tmp_path: Path, unloaded_left: bool
) -> None:
    _import(
        live_app,
        tmp_path,
        [*_shops(50, "ACME WIDGETS"), ("2026-11-01", "BOLT AND NUT CO", "8.20")],
    )
    log_in_existing(page)
    next_load = re.compile(r"/review\?page=2")
    page.route(next_load, lambda route: route.abort())
    page.goto("/review")
    expect(page.locator(CARDS)).to_have_count(50)
    if not unloaded_left:
        # Mark the unloaded card reviewed behind the page's back, then let the load run: it brings
        # nothing, while another payment is flagged after it was asked for.
        with live_app.state.session_factory() as session:
            session.execute(
                update(Transaction)
                .where(Transaction.original_description == "BOLT AND NUT CO")
                .values(reviewed=True)
            )
            session.commit()
        page.unroute(next_load)
        _scroll_to_end(page)
        expect(page.get_by_test_id("review-more")).to_have_count(0)
        with live_app.state.session_factory() as session:
            session.execute(
                update(Transaction)
                .where(Transaction.original_description == "BOLT AND NUT CO")
                .values(reviewed=False)
            )
            session.commit()
    card = page.locator(CARDS).first
    card.get_by_label("Category").select_option(label="Shopping")
    card.get_by_label("Merchant or keyword to match").fill("ACME")

    card.get_by_role("button", name="Mark reviewed").click()

    expect(page.locator(CARDS)).to_have_count(0)
    expect(page.get_by_test_id("to-review-count")).to_have_text("1")
    note = page.get_by_test_id("reload-note")
    if unloaded_left:
        expect(page.get_by_test_id("review-more")).to_have_count(1)
        expect(note).to_be_hidden()
    else:
        expect(note).to_be_visible()


def test_a_failed_load_fits_a_dark_phone_screen(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, [*_shops(50), ("2026-11-01", "EXAMPLE STALL", "8.00")])
    page.set_viewport_size({"width": 390, "height": 800})
    page.emulate_media(color_scheme="dark")
    log_in_existing(page)
    page.route(re.compile(r"/review\?page=2"), lambda route: route.fulfill(status=500))
    page.goto("/review")

    _scroll_to_end(page)

    retry = page.get_by_role("button", name="Try again")
    expect(retry).to_be_visible()
    expect(page.get_by_text("Couldn't load more")).to_be_visible()
    expect(page.get_by_role("link", name="Load more payments")).to_be_hidden()
    box = retry.bounding_box()
    assert box is not None
    assert box["height"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_a_load_that_times_out_offers_try_again(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _import(live_app, tmp_path, [*_shops(50), ("2026-11-01", "EXAMPLE STALL", "8.00")])
    log_in_existing(page)
    page.goto("/review")
    link = page.get_by_role("link", name="Load more payments")
    expect(link).to_have_attribute("hx-request", '{"timeout": 30000}')
    link.evaluate("(a) => a.setAttribute('hx-request', '{\"timeout\": 200}')")
    held: list[Route] = []
    page.route(re.compile(r"/review\?page=2"), held.append)  # never answered

    _scroll_to_end(page)

    expect(page.get_by_role("button", name="Try again")).to_be_visible()
    assert len(held) == 1  # nothing retries by itself


# The two places htmx differs from ADR-012's wording (see the T043 decisions): pinned here so an
# upgrade that changes either is noticed.


def test_htmx_rejects_a_root_margin_on_an_intersect_trigger(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/review")

    errors = page.evaluate(
        """() => {
          const seen = [];
          document.addEventListener("htmx:syntax:error", (e) => seen.push(e.detail.token));
          const link = document.createElement("a");
          link.setAttribute("hx-get", "/review");
          link.setAttribute("hx-trigger", "intersect once rootMargin:600px, click");
          document.body.append(link);
          window.htmx.process(link);
          return seen;
        }"""
    )

    assert errors[:1] == [":"]  # the colon after rootMargin: htmx knows no such modifier


def test_htmx_logs_an_error_for_an_out_of_band_swap_with_no_target(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/dashboard")  # no Review list, so app.js leaves the response alone
    problems = _record_problems(page)

    page.evaluate(
        """() => window.htmx.swap(
          document.body,
          '<div id="review-card-999" hx-swap-oob="delete"></div>',
          { swapStyle: "none" },
        )"""
    )

    assert any("htmx:oobErrorNoTarget" in problem for problem in problems)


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
