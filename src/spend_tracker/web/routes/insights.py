"""The Insights page: ranked recommendations for one month."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.services import imports, insights
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs the Insights page links to."""

    def month(self, month: str) -> str:
        """Another month of the Insights page."""
        return f"/insights?{urlencode({'month': month})}"

    def transaction(self, month: str, description: str) -> str:
        """The Transactions page for one month, searching for a description."""
        return f"/transactions?{urlencode({'month': month, 'q': description})}"


@router.get("/insights", response_class=HTMLResponse)
def insights_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    report = insights.insights_for_month(session, month)
    settings = imports.display_settings(session)
    context: dict[str, object] = {
        "active": "insights",
        "selected_month": report.month or "",
        "report": report,
        "links": Links(),
        "currency": settings.currency,
        "date_format": settings.date_format,
    }
    return templates.TemplateResponse(request, "insights/index.html", context)
