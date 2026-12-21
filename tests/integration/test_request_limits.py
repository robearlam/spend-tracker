"""Body size limits: a small cap for every form, the large one only for a logged-in import."""

import asyncio
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, select
from starlette.routing import Route
from starlette.types import Message, Receive, Scope, Send

from spend_tracker.db.models import Account, LoginAttempt, UserSession
from spend_tracker.domain.statement_reader.models import ExtractedPage
from spend_tracker.domain.thresholds import MAX_FORM_BODY_BYTES, MAX_UPLOAD_FILES
from spend_tracker.web import middleware
from tests.fakes.clock import FakeClock
from tests.fakes.pdf import FakePdfExtractor
from tests.support import statements
from tests.support.html import form_value, visible_text
from tests.support.site import AppFactory, Site

PDF = b"%PDF-1.7 fake"
LINES = ["2026-11-02  EXAMPLE FRESHWAY 3021  15.10"]
SMALL_CAP = 2_000


@pytest.fixture
def fake_site(
    app_factory: AppFactory, fake_clock: FakeClock, fake_pdf: FakePdfExtractor, tmp_path: Path
) -> Site:
    """A logged-in browser on an app that reads PDFs with the shared fake extractor."""
    client = app_factory(clock=fake_clock, pdf_extractor=fake_pdf)
    site = Site(client, app_factory, fake_clock, tmp_path / "data")
    site.start()
    return site


def _count(
    client: TestClient, model: type[Account] | type[LoginAttempt] | type[UserSession]
) -> int:
    app = client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        return int(session.scalar(select(func.count()).select_from(model)) or 0)


def _upload(site: Site, files: list[tuple[str, bytes]]) -> Response:
    token = form_value(site.client.get("/import").text, "csrf_token")
    response: Response = site.client.post(
        "/import",
        data={"csrf_token": token},
        files=[("files", (name, content, "application/pdf")) for name, content in files],
        follow_redirects=False,
    )
    return response


def _chunks(prefix: bytes, filler: int) -> Iterator[bytes]:
    """A body with no Content-Length: the prefix, then ``filler`` bytes in small pieces."""
    yield prefix
    for _ in range(filler // 500):
        yield b"a" * 500


# -- one megabyte to the open pages ---------------------------------------------------------------


def test_a_1_mb_body_to_login_is_refused_and_creates_nothing(
    site: Site, client: TestClient
) -> None:
    site.create_account()
    token = form_value(client.get("/login").text, "csrf_token")

    response = client.post(
        "/login",
        data={"csrf_token": token, "username": "owner", "password": "x" * 1_000_000},
        follow_redirects=False,
    )

    assert response.status_code == 413
    assert "too big" in visible_text(response.text)
    assert _count(client, UserSession) == 0
    assert _count(client, LoginAttempt) == 0


def test_a_1_mb_body_to_setup_is_refused_and_creates_nothing(client: TestClient) -> None:
    token = form_value(client.get("/setup").text, "csrf_token")

    response = client.post(
        "/setup",
        data={
            "csrf_token": token,
            "username": "owner",
            "password": "x" * 1_000_000,
            "confirm_password": "x" * 1_000_000,
            "currency": "AUD",
            "date_format": "DD/MM/YYYY",
        },
        follow_redirects=False,
    )

    assert response.status_code == 413
    assert _count(client, Account) == 0


def test_a_logged_out_statement_sized_upload_is_refused_without_reading_the_body(
    fake_site: Site,
) -> None:
    app = fake_site.client.app
    assert isinstance(app, FastAPI)
    sent: list[Message] = []

    async def receive() -> Message:
        raise AssertionError("the body must not be read")

    async def send(message: Message) -> None:
        sent.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/import",
        "raw_path": b"/import",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"testserver"),
            (b"content-type", b"multipart/form-data; boundary=xyz"),
            (b"content-length", str(10 * 1024 * 1024).encode()),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }

    # A thread of its own: another test's browser may have left an event loop on this one.
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, app(scope, receive, send)).result()

    assert sent[0]["status"] == 413


def test_the_form_cap_is_64_kb() -> None:
    assert MAX_FORM_BODY_BYTES == 64 * 1024


# -- the cap holds for every way of sending a body ------------------------------------------------


def test_a_declared_length_over_the_cap_is_refused_with_a_header_token(
    fake_site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_FORM_BODY_BYTES", SMALL_CAP)
    token = form_value(fake_site.client.get("/settings").text, "csrf_token")

    response = fake_site.client.post(
        "/settings",
        content=b"currency=AUD&junk=" + b"a" * (SMALL_CAP * 2),
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "x-csrf-token": token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 413


def test_a_small_header_token_post_still_works(
    fake_site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_FORM_BODY_BYTES", SMALL_CAP)
    token = form_value(fake_site.client.get("/settings").text, "csrf_token")

    response = fake_site.client.post(
        "/settings",
        content=b"currency=AUD&date_format=DD%2FMM%2FYYYY",
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "x-csrf-token": token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303


def test_a_chunked_body_with_the_token_in_the_form_is_cut_off(
    fake_site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_FORM_BODY_BYTES", SMALL_CAP)
    token = form_value(fake_site.client.get("/settings").text, "csrf_token")

    response = fake_site.client.post(
        "/settings",
        content=_chunks(f"csrf_token={token}&junk=".encode(), SMALL_CAP * 3),
        headers={"content-type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )

    assert response.status_code == 413


def test_a_chunked_body_with_the_token_in_a_header_is_cut_off_inside_the_route(
    fake_site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_FORM_BODY_BYTES", SMALL_CAP)
    token = form_value(fake_site.client.get("/settings").text, "csrf_token")

    response = fake_site.client.post(
        "/settings",
        content=_chunks(b"currency=AUD&junk=", SMALL_CAP * 3),
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "x-csrf-token": token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 413
    assert "too big" in visible_text(response.text)


class _StreamsThenReads:
    """A test-only endpoint: it starts a 200 response, then reads a body past the cap."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"first part", "more_body": True})
        try:
            while (await receive()).get("more_body"):
                pass
        except (middleware.BodyTooLargeError, BaseExceptionGroup):
            pass  # the base middleware wraps the cut-off in a group
        await send({"type": "http.response.body", "body": b"", "more_body": False})


def test_a_response_that_has_started_is_not_replaced_by_the_too_large_page(
    fake_site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_FORM_BODY_BYTES", SMALL_CAP)
    app = fake_site.client.app
    assert isinstance(app, FastAPI)
    app.router.routes.insert(0, Route("/test-stream", _StreamsThenReads(), methods=["POST"]))
    token = form_value(fake_site.client.get("/settings").text, "csrf_token")
    cookies = "; ".join(f"{name}={value}" for name, value in fake_site.client.cookies.items())
    chunks = [
        {"type": "http.request", "body": b"a" * SMALL_CAP, "more_body": True},
        {"type": "http.request", "body": b"a" * SMALL_CAP, "more_body": False},
    ]
    sent: list[Message] = []

    async def receive() -> Message:
        return chunks.pop(0)

    async def send(message: Message) -> None:
        sent.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/test-stream",
        "raw_path": b"/test-stream",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"testserver"),
            (b"content-type", b"application/octet-stream"),
            (b"x-csrf-token", token.encode()),
            (b"cookie", cookies.encode()),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, app(scope, receive, send)).result()

    starts = [message for message in sent if message["type"] == "http.response.start"]
    assert [message["status"] for message in starts] == [200]
    bodies = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    assert bodies == b"first part"
    assert sent[-1] == {"type": "http.response.body", "body": b"", "more_body": False}


# -- the large cap is for a logged-in import only -------------------------------------------------


def test_a_logged_in_import_may_be_bigger_than_the_form_cap(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, [statements.LAYOUT_C_HEADER, *LINES])]

    response = _upload(fake_site, [("big.pdf", PDF + b"0" * (MAX_FORM_BODY_BYTES * 2))])

    assert response.status_code == 303


def test_the_most_files_an_import_allows_are_accepted(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, [statements.LAYOUT_C_HEADER, *LINES])]

    response = _upload(
        fake_site, [(f"statement-{n}.pdf", PDF + b"0" * 20_000) for n in range(MAX_UPLOAD_FILES)]
    )

    assert response.status_code == 303


def test_the_same_upload_from_a_logged_out_browser_is_refused(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_site.client.cookies.clear()
    page = fake_site.client.get("/login")
    token = form_value(page.text, "csrf_token")

    response = fake_site.client.post(
        "/import",
        data={"csrf_token": token},
        files=[("files", ("big.pdf", PDF + b"0" * (MAX_FORM_BODY_BYTES * 2), "application/pdf"))],
        follow_redirects=False,
    )

    assert response.status_code == 413
    assert fake_pdf.calls == []
