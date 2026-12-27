"""The shared timeframe picker macro used by a page other than Transactions (ADR-014)."""

import datetime as dt

from spend_tracker.domain.periods import Period, PeriodKind, PeriodParams
from spend_tracker.services.timeframes import TimeframeView
from spend_tracker.web.templating import templates

_PAGE = (
    '{% from "macros/timeframe_picker.html" import timeframe_picker %}'
    '{{ timeframe_picker(timeframe, "DD/MM/YYYY", href, "/elsewhere", hidden) }}'
)


def _href(params: PeriodParams) -> str:
    return "/elsewhere?" + "&".join(f"{name}={value}" for name, value in params)


def test_the_range_form_takes_its_action_and_hidden_fields_from_the_caller() -> None:
    params = (("from", "2026-11-03"), ("to", "2026-11-09"))
    timeframe = TimeframeView(
        kind=PeriodKind.CUSTOM,
        period=Period(PeriodKind.CUSTOM, dt.date(2026, 11, 3), dt.date(2026, 11, 10)),
        params=params,
        previous=None,
        next=None,
        choices=((PeriodKind.CUSTOM, params),),
        from_value="2026-11-03",
        to_value="2026-11-09",
        range_error=None,
    )
    hidden = [("first", "kept"), ("second", None), ("third", ""), ("fourth", 0)]

    html = templates.env.from_string(_PAGE).render(timeframe=timeframe, href=_href, hidden=hidden)

    assert 'action="/elsewhere"' in html
    assert 'href="/elsewhere?from=2026-11-03&amp;to=2026-11-09"' in html
    assert 'name="shown_from" value="2026-11-03"' in html
    assert 'name="shown_to" value="2026-11-09"' in html
    assert 'name="first" value="kept"' in html
    assert 'name="fourth" value="0"' in html
    assert 'name="second"' not in html
    assert 'name="third"' not in html
    assert 'name="from" value="2026-11-03"' in html
    assert 'name="to" value="2026-11-09"' in html
    assert "/transactions" not in html
