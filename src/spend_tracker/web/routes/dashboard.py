"""The dashboard: one month of spending, and the transactions card that filters on its own."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from spend_tracker.services import imports, insights, reports
from spend_tracker.web.charts import bars_data, doughnut_data
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()

TRANSACTIONS_CARD_ID = "dashboard-transactions"


def _number(text: str | None) -> int | None:
    """``text`` as an integer, or None when it is missing or not a number."""
    try:
        return int(text) if text is not None else None
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs the dashboard links to, each keeping what it is not changing."""

    report: reports.MonthlyDashboard

    def month(self, month: str) -> str:
        """Another month of the dashboard (the transactions card's filters are dropped)."""
        return f"/dashboard?{urlencode({'month': month})}"

    def all_transactions(self) -> str:
        """The Transactions page for this month, keeping the card's search and category."""
        card = self.report.transactions
        params: list[tuple[str, str]] = [("month", self.report.month or "")]
        if card.search:
            params.append(("q", card.search))
        if card.category_id is not None:
            params.append(("category", str(card.category_id)))
        return f"/transactions?{urlencode(params)}"

    def all_recommendations(self) -> str:
        """The Insights page for this month."""
        return f"/insights?{urlencode({'month': self.report.month or ''})}"


@router.get("/", response_class=RedirectResponse, status_code=303)
def home() -> RedirectResponse:
    return RedirectResponse("/dashboard", status_code=303)


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    q: Annotated[str, Query()] = "",
    category: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    report = reports.monthly_dashboard(
        session, month=month, search=q, category_id=_number(category)
    )
    settings = imports.display_settings(session)
    context: dict[str, object] = {
        "active": "dashboard",
        "selected_month": report.month or "",
        "report": report,
        "links": Links(report),
        "currency": settings.currency,
        "date_format": settings.date_format,
    }
    is_card_request = (
        request.headers.get("hx-request") == "true"
        and request.headers.get("hx-target") == TRANSACTIONS_CARD_ID
    )
    if is_card_request and report.has_any_transactions:
        return templates.TemplateResponse(request, "dashboard/_transactions.html", context)
    context["recommendations"] = insights.top_recommendations(session, report.month)
    context["doughnut"] = doughnut_data(report, settings.currency)
    context["bars"] = bars_data(report, settings.currency)
    return templates.TemplateResponse(request, "dashboard/index.html", context)
