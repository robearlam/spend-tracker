"""Import history, the delete-an-import question and its answer, through the real app."""

from datetime import timedelta
from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, form_value, link_href, visible_text
from tests.support.site import Site

HTMX = {"HX-Request": "true"}
HISTORY = "/import/history"
DELETED = "Import deleted. You can import its statements again."


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


def _import_november(site: Site, tmp_path: Path) -> None:
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))


# -- logged out and CSRF ---------------------------------------------------------------------


def test_logged_out_visitors_are_sent_to_login(site: Site) -> None:
    site.create_account()
    for path in (HISTORY, f"{HISTORY}/1/delete"):
        response = site.get(path)
        assert (response.status_code, response.headers["location"]) == (303, "/login"), path
    token = form_value(site.client.get("/login").text, "csrf_token")
    response = site.client.post(
        f"{HISTORY}/1/delete", data={"csrf_token": token}, follow_redirects=False
    )
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_deleting_needs_a_csrf_token_and_deletes_nothing(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    [record] = started.import_history()

    response = started.client.post(f"{HISTORY}/{record.id}/delete", follow_redirects=False)

    assert response.status_code == 403
    assert len(started.transactions()) == 7
    assert len(started.import_history()) == 1


# -- the list --------------------------------------------------------------------------------


def test_the_empty_state_points_to_import(started: Site) -> None:
    html = started.client.get(HISTORY).text
    text = visible_text(html)
    assert "No imports yet" in text
    assert "Import your credit card statement PDFs and each import will be listed here." in text
    assert elements_with_testid(html, "import-row") == []
    assert link_href(html, "Import statements") == "/import"


def test_a_row_shows_when_what_and_how_many(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    html = started.client.get(HISTORY).text

    [row] = elements_with_testid(html, "import-row")

    assert row.times[0] == ("2026-12-01T09:00:00+00:00", "01/12/2026")
    assert "09:00 UTC" in row.text
    assert [f.text for f in row.nested if f.testid == "import-file"] == ["november.pdf"]
    assert row.child_text("imported-count") == "7"
    assert row.child_text("duplicate-count") == "0"
    assert "7 imported, 0 duplicates" in row.text
    assert [shown for _, shown in row.times[1:]] == ["01/11/2026", "30/11/2026"]
    assert "Delete this import" in visible_text(html)


def test_the_date_follows_the_account_date_format(site: Site, tmp_path: Path) -> None:
    site.start(date_format="YYYY-MM-DD")
    _import_november(site, tmp_path)
    [row] = elements_with_testid(site.client.get(HISTORY).text, "import-row")
    assert row.times[0][1] == "2026-12-01"


def test_newest_import_comes_first_and_a_missing_period_is_not_found(
    started: Site, builders: Builders, tmp_path: Path
) -> None:
    _import_november(started, tmp_path)
    started.clock.advance(timedelta(hours=2))
    builders.import_rows([("2026-11-20", "EXAMPLE CAFE HILLTON", "5.50")])

    records = started.import_history()

    assert [record.files for record in records] == [["seed-001.pdf"], ["november.pdf"]]
    assert records[0].imported == 1
    html = started.client.get(HISTORY).text
    first, second = elements_with_testid(html, "import-row")
    assert "11:00 UTC" in first.text
    assert "09:00 UTC" in second.text
    assert "Not found" in first.text
    assert "Not found" not in second.text


def test_one_duplicate_is_worded_in_the_singular(started: Site, builders: Builders) -> None:
    first: list[Row] = [("2026-11-03", "EXAMPLE CAFE HILLTON", "5.50")]
    builders.import_rows(first)
    builders.import_rows([*first, ("2026-11-04", "EXAMPLE BOOKS NORTHTOWN", "12.00")])

    [newest, oldest] = started.import_history()

    assert (newest.imported, newest.duplicates) == (1, 1)
    assert "1 imported, 1 duplicate" in newest.text
    assert "1 duplicates" not in newest.text
    assert "1 imported, 0 duplicates" in oldest.text


def test_the_counts_are_the_saved_ones_not_a_recount(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    started.delete_transaction(started.transactions()[0])

    [record] = started.import_history()

    assert (record.imported, record.duplicates) == (7, 0)


def test_the_import_page_links_to_history(started: Site, tmp_path: Path) -> None:
    assert link_href(started.client.get("/import").text, "Import history") == HISTORY
    _import_november(started, tmp_path)
    assert link_href(started.client.get("/import").text, "Import history") == HISTORY


# -- the question and the answer ---------------------------------------------------------------


def test_the_question_counts_the_live_transactions(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    [record] = started.import_history()
    path = f"{HISTORY}/{record.id}/delete"

    def question() -> str:
        [asked] = elements_with_testid(started.client.get(path).text, "delete-import-question")
        return asked.text

    assert question() == "Delete this import and its 7 transactions? This can't be undone."
    started.delete_transaction(started.transactions()[0])
    assert question() == "Delete this import and its 6 transactions? This can't be undone."
    for row in started.transactions()[:5]:
        started.delete_transaction(row)
    assert question() == "Delete this import and its 1 transaction? This can't be undone."


def test_the_dialog_is_a_fragment_and_the_plain_page_is_complete(
    started: Site, tmp_path: Path
) -> None:
    _import_november(started, tmp_path)
    [record] = started.import_history()
    path = f"{HISTORY}/{record.id}/delete"

    fragment = started.client.get(path, headers=HTMX)
    page = started.client.get(path)

    assert "<dialog" in fragment.text
    assert "<html" not in fragment.text
    assert "<html" in page.text
    assert "<dialog" not in page.text
    for html in (fragment.text, page.text):
        assert [f.text for f in elements_with_testid(html, "delete-import-file")] == [
            "november.pdf"
        ]
        assert "Imported" in visible_text(html)
        assert link_href(html, "Cancel") == HISTORY
        assert form_value(html, "csrf_token")
    assert "Delete import" in visible_text(fragment.text)


def test_unknown_imports_answer_404(started: Site) -> None:
    assert started.client.get(f"{HISTORY}/999/delete").status_code == 404
    assert started.client.get(f"{HISTORY}/999/delete", headers=HTMX).status_code == 404
    page = started.client.get("/import")
    response = started.client.post(
        f"{HISTORY}/999/delete",
        data={"csrf_token": form_value(page.text, "csrf_token")},
        follow_redirects=False,
    )
    assert response.status_code == 404


def test_deleting_redirects_to_history_with_the_alert(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    [record] = started.import_history()
    path = f"{HISTORY}/{record.id}/delete"
    token = form_value(started.client.get(path).text, "csrf_token")

    response = started.client.post(path, data={"csrf_token": token}, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, f"{HISTORY}?deleted=1")
    followed = visible_text(started.client.get(response.headers["location"]).text)
    assert DELETED in followed
    assert "No imports yet" in followed
    assert started.transactions() == []
    assert DELETED not in visible_text(started.client.get(f"{HISTORY}?deleted=yes").text)
    assert DELETED not in visible_text(started.client.get(HISTORY).text)


def test_an_htmx_delete_answers_with_hx_redirect(started: Site, tmp_path: Path) -> None:
    _import_november(started, tmp_path)
    [record] = started.import_history()
    path = f"{HISTORY}/{record.id}/delete"
    token = form_value(started.client.get(path).text, "csrf_token")

    response = started.client.post(
        path, data={"csrf_token": token}, headers=HTMX, follow_redirects=False
    )

    assert response.status_code == 200
    assert response.headers["hx-redirect"] == f"{HISTORY}?deleted=1"
    assert started.import_history() == []


def test_deleting_one_import_leaves_the_other(
    started: Site, builders: Builders, tmp_path: Path
) -> None:
    _import_november(started, tmp_path)
    builders.import_rows([("2026-11-20", "EXAMPLE CAFE HILLTON", "5.50")])
    first = next(r for r in started.import_history() if r.files == ["november.pdf"])

    started.delete_import(first)

    assert [r.files for r in started.import_history()] == [["seed-001.pdf"]]
    assert [row.description for row in started.transactions()] == ["EXAMPLE CAFE HILLTON"]
