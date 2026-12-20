"""The skeleton's end-to-end path over HTTP: health check, the framed page, security headers."""

from fastapi.testclient import TestClient

from spend_tracker.version import get_version
from tests.support.site import Site


def test_healthz_returns_ok(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.text == "ok"


def test_dashboard_renders_inside_the_shared_frame(site: Site, client: TestClient) -> None:
    site.start()
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "No spending to show yet" in response.text
    assert f"Spend Tracker v{get_version()}" in response.text
    for label in ("Dashboard", "Transactions", "Import", "Review", "Insights", "Settings"):
        assert label in response.text


def test_every_response_carries_the_security_headers(site: Site, client: TestClient) -> None:
    site.start()
    for path in ("/dashboard", "/healthz", "/login", "/missing"):
        headers = client.get(path).headers
        assert "script-src 'self'" in headers["content-security-policy"]
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert headers["referrer-policy"] == "same-origin"


def test_page_has_no_inline_script_or_style(site: Site, client: TestClient) -> None:
    site.start()
    html = client.get("/dashboard").text
    assert "style=" not in html
    assert "<script>" not in html
