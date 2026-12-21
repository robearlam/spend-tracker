"""The Insights page: ranked recommendations for one month, and its Budgets card."""

from dataclasses import dataclass, field
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.services import imports, insights
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()

PAGE_PATH = "/insights"


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs the Insights page links to."""

    def month(self, month: str) -> str:
        """Another month of the Insights page."""
        return f"{PAGE_PATH}?{urlencode({'month': month})}"

    def suggest(self, month: str) -> str:
        """The Budgets card in suggest mode for a month."""
        return f"{PAGE_PATH}?{urlencode({'month': month, 'suggest': '1'})}"

    def transaction(self, month: str, description: str) -> str:
        """The Transactions page for one month, searching for a description."""
        return f"/transactions?{urlencode({'month': month, 'q': description})}"


@dataclass(frozen=True, slots=True)
class SuggestionForm:
    """What a refused "Save budgets" shows back: the text typed in each row, and each bad row's
    message, by category id."""

    typed: dict[int, str] = field(default_factory=dict)
    errors: dict[int, str] = field(default_factory=dict)


def render_page(
    request: Request,
    session: Session,
    month: str | None,
    *,
    suggest: bool = False,
    form: SuggestionForm | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """The whole page; a refused budget save comes back through here with a 400."""
    report = insights.insights_for_month(session, month, suggest=suggest)
    settings = imports.display_settings(session)
    context: dict[str, object] = {
        "active": "insights",
        "selected_month": report.month or "",
        "report": report,
        "links": Links(),
        "currency": settings.currency,
        "date_format": settings.date_format,
        "suggestion_form": form or SuggestionForm(),
    }
    return templates.TemplateResponse(
        request, "insights/index.html", context, status_code=status_code
    )


@router.get("/insights", response_class=HTMLResponse)
def insights_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    suggest: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    return render_page(request, session, month, suggest=suggest == "1")
