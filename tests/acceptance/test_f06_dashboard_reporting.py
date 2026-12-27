"""PRD 006: "Spend over time" moves from the Dashboard to Reporting."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.html import link_href, tag_attribute, visible_text
from tests.support.site import Site


def _import_november(site: Site, directory: Path) -> None:
    site.start()
    site.confirm(site.upload(statements.layout_a(directory, "november.pdf")))


@pytest.mark.skip(reason="pending: F6 chart moves to Reporting (T051)")
def test_f06_the_dashboard_links_to_reporting_instead_of_the_chart(
    site: Site, tmp_path: Path
) -> None:
    """PRD 006: the Dashboard for November 2026 has no "Spend over time" heading or chart;
    `See more in Reporting` opens Reporting on November 2026."""
    _import_november(site, tmp_path)

    html = site.get("/dashboard?month=2026-11").text

    assert "Spend over time" not in visible_text(html)
    assert "over-time-heading" not in html
    href = link_href(html, "See more in Reporting")
    assert href == "/reporting?month=2026-11"
    assert site.report(href).label == "November 2026"
    assert site.dashboard("2026-11").total == "$93.35"


@pytest.mark.skip(reason="pending: F6 chart moves to Reporting (T051)")
def test_f06_the_reporting_chart_has_no_caption_text(site: Site, tmp_path: Path) -> None:
    """PRD 006 (AT-157 on Reporting): the panel shows its heading, legend and chart with no other
    text over them; the screen reader table stays and is labelled by the heading."""
    _import_november(site, tmp_path)

    html = site.get("/reporting?month=2026-11").text
    text = visible_text(html)

    assert "Spend over time" in text
    assert "Spend by month and category" not in text
    chart_onwards = html[html.index('id="over-time-heading"') :]
    chart_onwards = chart_onwards[chart_onwards.index("<canvas") :]
    assert tag_attribute(chart_onwards, "table", "aria-labelledby") == "over-time-heading"
