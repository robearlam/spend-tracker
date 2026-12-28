"""The Reporting page: the spend of one timeframe and category (ADR-014)."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.domain.months import month_of
from spend_tracker.domain.periods import PeriodKind, PeriodParams
from spend_tracker.services import imports, reporting
from spend_tracker.web.charts import bars_data, breakdown_data
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs of the page being shown, each keeping the chosen category."""

    category_id: int | None

    def to(self, timeframe: PeriodParams) -> str:
        """Another timeframe, same category."""
        params = list(timeframe)
        if self.category_id is not None:
            params.append(("category", str(self.category_id)))
        return f"/reporting?{urlencode(params)}"

    def choose(self, category_id: int, timeframe: PeriodParams) -> str:
        """Another category, same timeframe."""
        return Links(category_id).to(timeframe)

    def merchant(self, timeframe: PeriodParams, rank: int, page: int = 1) -> str:
        """The page with the top merchant at ``rank`` open. Merchants are never named in a URL."""
        params = [("open", str(rank))]
        if page > 1:
            params.append(("page", str(page)))
        return f"{self.to(timeframe)}&{urlencode(params)}"

    def see_all(self, timeframe: PeriodParams) -> str:
        """The same selection on Transactions."""
        return self.to(timeframe).replace("/reporting", "/transactions", 1)


def _number(text: str | None) -> int | None:
    """``text`` as an integer, or None when it is missing or not a number."""
    try:
        return int(text) if text is not None else None
    except ValueError:
        return None


@router.get("/reporting", response_class=HTMLResponse)
def reporting_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    week: Annotated[str | None, Query()] = None,
    year: Annotated[str | None, Query()] = None,
    date_from: Annotated[str | None, Query(alias="from")] = None,
    date_to: Annotated[str | None, Query(alias="to")] = None,
    shown_from: Annotated[str | None, Query()] = None,
    shown_to: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    open_: Annotated[str | None, Query(alias="open")] = None,
    page: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    rank = _number(open_)
    page_number = _number(page) or 1
    # HTMX asks for one merchant's panel; any other request gets the whole page.
    if (
        rank is not None
        and request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == f"report-merchant-{rank}"
    ):
        found = reporting.merchant_panel(
            session,
            rank=rank,
            page=page_number,
            category_id=_number(category),
            month=month,
            week=week,
            year=year,
            date_from=date_from,
            date_to=date_to,
            shown_from=shown_from,
            shown_to=shown_to,
        )
        shown, panel = found if found else (None, None)
        settings = imports.display_settings(session)
        return templates.TemplateResponse(
            request,
            "reporting/_merchant.html",
            {
                "panel": panel,
                "timeframe": shown,
                "links": Links(panel.category_id if panel else None),
                "currency": settings.currency,
                "date_format": settings.date_format,
            },
        )
    report = reporting.spending_report(
        session,
        category_id=_number(category),
        month=month,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
        open_rank=rank,
        page=page_number,
    )
    settings = imports.display_settings(session)
    timeframe = report.timeframe
    selected_month = ""
    if timeframe and timeframe.period and timeframe.kind is PeriodKind.MONTH:
        selected_month = month_of(timeframe.period.start)
    links = Links(report.category_id)
    bar_urls: list[str | None] = []
    bars: dict[str, object] | None = None
    if report.over_time:
        bar_urls = [links.to(bar.link) if bar.link else None for bar in report.over_time.bars]
        bars = bars_data(report.over_time, settings.currency, bar_urls)
    doughnut = breakdown_data(report.breakdown, settings.currency) if report.breakdown else None
    return templates.TemplateResponse(
        request,
        "reporting/index.html",
        {
            "active": "reporting",
            "report": report,
            "panel": report.opened,
            "links": links,
            "bars": bars,
            "bar_urls": bar_urls,
            "doughnut": doughnut,
            "selected_month": selected_month,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )
