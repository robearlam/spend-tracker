"""PRD 007: a new version is never mixed with the previous version's static files (ADR-015)."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import log_in_existing
from tests.support.builders import REPORTING_ROWS, REPORTING_TAUGHT, Builders
from tests.support.html import elements_with_testid, static_addresses
from tests.support.site import Site

STYLES_AND_SCRIPTS = [
    "/static/css/app.css",
    "/static/js/app.js",
    "/static/js/charts.js",
    "/static/vendor/chart.umd.min.js",
    "/static/vendor/htmx.min.js",
]
ICONS = [
    "/static/icons/apple-touch-icon.png",
    "/static/icons/favicon.ico",
    "/static/icons/favicon.svg",
]
FILES = sorted(STYLES_AND_SCRIPTS + ICONS)
BARS_DRAWN = """canvas => {
    const chart = Chart.getChart(canvas);
    const heights = chart.data.labels.map(() => 0);
    chart.data.datasets.forEach((_, series) => {
        chart.getDatasetMeta(series).data.forEach((bar, column) => {
            heights[column] += Math.abs(bar.base - bar.y) || 0;
        });
    });
    return heights;
}"""


def _seed(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(REPORTING_ROWS, teach=REPORTING_TAUGHT)


def _addresses(site: Site, path: str) -> list[str]:
    response = site.get(path)
    assert response.status_code == 200, f"{path} answered {response.status_code}"
    return static_addresses(response.text)


@pytest.mark.skip(reason="pending: T055 versioned static addresses")
@pytest.mark.usefixtures("built_assets")
def test_f13_every_address_carries_the_version_and_answers(site: Site, builders: Builders) -> None:
    """PRD 007: run 0.3.0 and open the Dashboard -> the page links app.css, app.js, charts.js,
    htmx and Chart.js with `?v=0.3.0`, each answers 200 with the file; the address without the
    parameter still works."""
    _seed(site, builders)
    app = site.run_as("0.3.0")

    addresses = _addresses(app, "/dashboard")

    assert sorted(addresses) == [f"{path}?v=0.3.0" for path in FILES]
    for address in addresses:
        versioned = app.get(address)
        plain = app.get(address.partition("?")[0])
        assert (versioned.status_code, plain.status_code) == (200, 200), address
        assert versioned.content == plain.content != b""
    [shown] = elements_with_testid(app.get("/settings").text, "version")
    assert shown.text == "v0.3.0"


@pytest.mark.skip(reason="pending: T055 versioned static addresses")
def test_f13_a_new_version_changes_every_address(site: Site, builders: Builders) -> None:
    """PRD 007: the same app run as 0.3.1 -> the same links end `?v=0.3.1`."""
    _seed(site, builders)
    before = _addresses(site.run_as("0.3.0"), "/dashboard")

    after = _addresses(site.run_as("0.3.1"), "/dashboard")

    assert before
    assert all(address.endswith("?v=0.3.0") for address in before)
    assert after == [address.replace("?v=0.3.0", "?v=0.3.1") for address in before]


@pytest.mark.skip(reason="pending: T055 versioned static addresses")
def test_f13_a_development_version_is_url_encoded(site: Site, builders: Builders) -> None:
    """PRD 007: version `0.2.2.dev22+gab3bb78` -> the links end `?v=0.2.2.dev22%2Bgab3bb78`."""
    _seed(site, builders)

    addresses = _addresses(site.run_as("0.2.2.dev22+gab3bb78"), "/dashboard")

    assert sorted(addresses) == [f"{path}?v=0.2.2.dev22%2Bgab3bb78" for path in FILES]


@pytest.mark.skip(reason="pending: T055 versioned static addresses")
def test_f13_no_page_has_an_address_without_the_version(site: Site) -> None:
    """PRD 007: the login and create-account pages, Reporting and Settings -> no `/static/`
    address in the HTML is without `?v=`."""
    app = site.run_as("0.3.0")
    pages = {"/setup": _addresses(app, "/setup")}

    app.start()
    for path in ("/reporting", "/settings", "/dashboard"):
        pages[path] = _addresses(app, path)
    app.logout()
    for path in ("/login", "/login/forgot"):
        pages[path] = _addresses(app, path)

    for path, addresses in pages.items():
        assert "/static/css/app.css?v=0.3.0" in addresses, path
        assert [a for a in addresses if not a.endswith("?v=0.3.0")] == [], path
    assert "/static/js/charts.js?v=0.3.0" in pages["/reporting"]


@pytest.mark.skip(reason="pending: T055 chart bars are checked as drawn")
@pytest.mark.browser
def test_f13_the_year_chart_draws_its_bars(page: Page, live_site: Site, tmp_path: Path) -> None:
    """PRD 007: open Reporting on Year, 2026 -> the chart holds drawn bars above August to
    November, read from the drawn bars' heights, not from the page's data."""
    _seed(live_site, Builders(live_site, tmp_path))
    log_in_existing(page)
    page.goto("/reporting?year=2026")
    panel = page.get_by_role("region", name="Spend over time")
    canvas = panel.locator("[data-chart-ready] canvas")
    expect(canvas).to_be_visible()

    heights = canvas.evaluate(BARS_DRAWN)

    assert [height > 0 for height in heights] == [False] * 7 + [True] * 4 + [False]
