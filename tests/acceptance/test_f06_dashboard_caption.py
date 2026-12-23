"""PRD 005: no stray text over the dashboard's "Spend over time" chart."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.html import tag_attribute, visible_text
from tests.support.site import Site

PENDING = "pending: F6 remove the text over the Spend over time chart"


@pytest.mark.skip(reason=PENDING)
def test_f06_the_spend_over_time_panel_has_no_caption_text(site: Site, tmp_path: Path) -> None:
    """PRD 005: the panel shows its heading, legend and chart with no other text over them; the
    screen reader table stays and is labelled by the heading."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))

    html = site.get("/dashboard?month=2026-11").text
    text = visible_text(html)

    assert "Spend over time" in text
    assert "Spend by month and category" not in text
    chart_onwards = html[html.index("<canvas") :]
    assert tag_attribute(chart_onwards, "table", "aria-labelledby") == "over-time-heading"
