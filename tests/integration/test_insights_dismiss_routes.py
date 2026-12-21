"""Marking a recommendation or subscription "Not relevant" through the real app, and Undo."""

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, form_value, forms_by_action
from tests.support.site import Site

HTMX = {"HX-Request": "true"}
MONTHS = ["2026-08", "2026-09", "2026-10", "2026-11"]
DISMISS = "/insights/dismiss"
UNDO = "/insights/dismiss/undo"


def _rows() -> list[Row]:
    return [(f"{month}-05", "EXAMPLE STREAM ONE", "16.99") for month in MONTHS] + [
        (f"{month}-08", "EXAMPLE STREAM TWO", "13.99") for month in MONTHS
    ]


@pytest.fixture
def started(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows([*_rows(), ("2026-11-15", "INTEREST CHARGED", "42.18")])
    return site


def _page(site: Site, query: str = "?month=2026-11") -> str:
    response = site.client.get(f"/insights{query}", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _token(site: Site) -> str:
    return form_value(site.client.get("/dashboard").text, "csrf_token")


def _post(
    site: Site,
    path: str,
    data: dict[str, str],
    *,
    htmx: bool = False,
    token: bool = True,
) -> Response:
    fields = dict(data)
    if token:
        fields["csrf_token"] = _token(site)
    response: Response = site.client.post(
        path, data=fields, headers=HTMX if htmx else None, follow_redirects=False
    )
    return response


def _merchants(html: str) -> list[str]:
    return [
        row.child_text("subscription-merchant")
        for row in elements_with_testid(html, "subscription-row")
    ]


@pytest.mark.parametrize("path", [DISMISS, UNDO])
def test_the_actions_need_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")
    response = site.client.post(
        path,
        data={"csrf_token": token, "kind": "fees", "key": "fees"},
        follow_redirects=False,
    )
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", [DISMISS, UNDO])
def test_the_actions_need_a_csrf_token(started: Site, path: str) -> None:
    data = {"kind": "fees", "key": "fees"}
    assert _post(started, path, data, token=False).status_code == 403
    assert _post(started, path, data, token=False, htmx=True).status_code == 403


@pytest.mark.parametrize(
    "data",
    [
        {"kind": "nonsense", "key": "fees"},
        {"kind": "budgets", "key": "1"},
        {"kind": "subscriptions", "key": "NO SUCH MERCHANT"},
        {"kind": "fees", "key": "other"},
        {"kind": "creep", "key": "999"},
    ],
)
def test_an_unknown_kind_or_key_is_a_404(started: Site, data: dict[str, str]) -> None:
    assert _post(started, DISMISS, {**data, "month": "2026-11"}).status_code == 404
    assert _post(started, DISMISS, {**data, "month": "2026-11"}, htmx=True).status_code == 404


@pytest.mark.parametrize("kind", ["nonsense", "budgets"])
def test_undo_with_an_unknown_kind_is_a_404(started: Site, kind: str) -> None:
    assert _post(started, UNDO, {"kind": kind, "key": "fees"}).status_code == 404


def test_every_recommendation_with_a_single_key_and_every_row_has_a_button(started: Site) -> None:
    html = _page(started)
    articles = elements_with_testid(html, "recommendation")
    for article in articles:
        aggregate = article.attrs["data-kind"] == "subscriptions" and (
            "recurring payments" in article.text
        )
        has_button = any(c.testid == "dismiss-recommendation" for c in article.nested)
        assert has_button != aggregate, article.text
    rows = elements_with_testid(html, "subscription-row")
    assert len(rows) == 2
    assert all(any(c.testid == "dismiss-recommendation" for c in row.nested) for row in rows)


def test_a_plain_post_dismisses_and_redirects_back_to_the_month(started: Site) -> None:
    response = _post(started, DISMISS, {"kind": "fees", "key": "fees", "month": "2026-11"})
    assert (response.status_code, response.headers["location"]) == (
        303,
        "/insights?month=2026-11",
    )
    assert not [
        a for a in elements_with_testid(_page(started), "recommendation") if "fees" in a.text
    ]
    without_month = _post(started, DISMISS, {"kind": "fees", "key": "fees"})
    assert without_month.headers["location"] == "/insights"


def test_the_htmx_post_returns_the_body_and_a_toast_with_undo(started: Site) -> None:
    response = _post(
        started,
        DISMISS,
        {"kind": "subscriptions", "key": "EXAMPLE STREAM TWO", "month": "2026-11"},
        htmx=True,
    )
    assert response.status_code == 200
    html = response.text
    assert 'id="insights-content"' in html
    assert "<html" not in html
    assert _merchants(html) == ["EXAMPLE STREAM ONE"]
    toast = elements_with_testid(html, "toast")[0]
    assert "Marked not relevant" in toast.text
    assert toast.child_text("toast-detail") == "EXAMPLE STREAM TWO"
    undo = forms_by_action(html, UNDO)[0]
    assert (undo["kind"], undo["key"], undo["month"]) == (
        "subscriptions",
        "EXAMPLE STREAM TWO",
        "2026-11",
    )
    assert 'hx-swap-oob="beforeend:#toasts"' in html


def test_dismissing_with_the_suggest_form_open_keeps_it_open(started: Site) -> None:
    data = {"kind": "subscriptions", "key": "EXAMPLE STREAM TWO", "month": "2026-11"}
    open_form = _post(started, DISMISS, {**data, "suggest": "1"}, htmx=True)
    assert open_form.status_code == 200
    assert 'id="suggest-form"' in open_form.text
    assert elements_with_testid(open_form.text, "suggest-form")
    dismiss_forms = forms_by_action(open_form.text, DISMISS)
    assert dismiss_forms
    assert all(form.get("suggest") == "1" for form in dismiss_forms)
    undo = forms_by_action(open_form.text, UNDO)[0]
    assert undo["suggest"] == "1"

    _post(started, UNDO, {**data, "suggest": "1"}, htmx=True)  # put it back for the next check
    closed = _post(started, DISMISS, data, htmx=True)
    assert not elements_with_testid(closed.text, "suggest-form")
    assert all("suggest" not in form for form in forms_by_action(closed.text, DISMISS))
    assert "suggest" not in forms_by_action(closed.text, UNDO)[0]


def test_undoing_with_the_suggest_form_open_keeps_it_open(started: Site) -> None:
    data = {"kind": "subscriptions", "key": "EXAMPLE STREAM TWO", "month": "2026-11"}
    _post(started, DISMISS, data)
    response = _post(started, UNDO, {**data, "suggest": "1"}, htmx=True)
    assert elements_with_testid(response.text, "suggest-form")
    assert all(form.get("suggest") == "1" for form in forms_by_action(response.text, DISMISS))


def test_a_plain_dismiss_or_undo_with_the_form_open_returns_to_it(started: Site) -> None:
    data = {"kind": "fees", "key": "fees", "month": "2026-11", "suggest": "1"}
    wanted = "/insights?month=2026-11&suggest=1"
    assert _post(started, DISMISS, data).headers["location"] == wanted
    assert _post(started, UNDO, data).headers["location"] == wanted
    assert "suggest" not in _post(started, DISMISS, {**data, "suggest": "0"}).headers["location"]


def test_undo_through_http_restores_the_row_and_the_article(started: Site) -> None:
    _post(started, DISMISS, {"kind": "fees", "key": "fees", "month": "2026-11"})
    assert "INTEREST CHARGED" not in _page(started)
    response = _post(started, UNDO, {"kind": "fees", "key": "fees", "month": "2026-11"}, htmx=True)
    assert response.status_code == 200
    assert 'id="insights-content"' in response.text
    assert not elements_with_testid(response.text, "toast")
    assert "You paid $42.18 in fees and interest this month" in response.text
    assert "You paid $42.18 in fees and interest this month" in _page(started)


def test_undo_of_a_dismissal_that_is_gone_is_a_no_op(started: Site) -> None:
    response = _post(started, UNDO, {"kind": "fees", "key": "fees", "month": "2026-11"})
    assert response.status_code == 303


def test_a_dismissed_subscription_stays_hidden_in_other_months(started: Site) -> None:
    _post(started, DISMISS, {"kind": "subscriptions", "key": "EXAMPLE STREAM TWO"})
    assert _merchants(_page(started, "?month=2026-10")) == ["EXAMPLE STREAM ONE"]
