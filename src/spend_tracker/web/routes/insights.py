"""The Insights page: ranked recommendations for one month, and its Budgets card."""

from dataclasses import dataclass, field
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import RecommendationNotFoundError
from spend_tracker.services import imports, insights
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()

PAGE_PATH = "/insights"


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs the Insights page links to."""

    def month(self, month: str, *, suggest: bool = False) -> str:
        """Another month of the Insights page (with the Budgets card in suggest mode, if asked)."""
        query = {"month": month, "suggest": "1"} if suggest else {"month": month}
        return f"{PAGE_PATH}?{urlencode(query)}"

    def suggest(self, month: str) -> str:
        """The Budgets card in suggest mode for a month."""
        return f"{PAGE_PATH}?{urlencode({'month': month, 'suggest': '1'})}"

    def reporting(self, month: str, category_id: int) -> str:
        """The Reporting page for one month and category."""
        return f"/reporting?{urlencode({'month': month, 'category': category_id})}"

    def transaction(self, month: str, description: str) -> str:
        """The Transactions page for one month, searching for a description."""
        return f"/transactions?{urlencode({'month': month, 'q': description})}"


@dataclass(frozen=True, slots=True)
class SuggestionForm:
    """What a refused "Save budgets" shows back: the text typed in each row, and each bad row's
    message, by category id."""

    typed: dict[int, str] = field(default_factory=dict)
    errors: dict[int, str] = field(default_factory=dict)
    message: str = ""  # about the form as a whole (a row that no longer exists)


def _context(
    session: Session, month: str | None, *, suggest: bool, form: SuggestionForm | None
) -> dict[str, object]:
    report = insights.insights_for_month(session, month, suggest=suggest)
    settings = imports.display_settings(session)
    return {
        "active": "insights",
        "selected_month": report.month or "",
        "report": report,
        "links": Links(),
        "currency": settings.currency,
        "date_format": settings.date_format,
        "suggestion_form": form or SuggestionForm(),
    }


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
    context = _context(session, month, suggest=suggest, form=form)
    return templates.TemplateResponse(
        request, "insights/index.html", context, status_code=status_code
    )


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def _month_url(month: str | None, *, suggest: bool = False) -> str:
    return Links().month(month, suggest=suggest) if month else PAGE_PATH


def _render_fragments(
    request: Request,
    session: Session,
    month: str | None,
    entry: insights.DismissedEntry | None,
    *,
    suggest: bool = False,
) -> HTMLResponse:
    """The Insights body for HTMX to swap in, with the toast (out of band) when an entry was
    just dismissed. With ``suggest`` the Budgets card stays in suggest mode."""
    context = _context(session, month, suggest=suggest, form=None)
    context["request"] = request
    html = templates.get_template("insights/_content.html").render(context)
    if entry is not None:
        report = context["report"]
        shown = report.month if isinstance(report, insights.InsightsReport) else None
        toast = {**context, "entry": entry, "month": shown or ""}
        html += templates.get_template("insights/_dismissed_toast.html").render(toast)
    return HTMLResponse(html)


@router.get("/insights", response_class=HTMLResponse)
def insights_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    suggest: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    return render_page(request, session, month, suggest=suggest == "1")


@router.post(PAGE_PATH + "/dismiss", response_model=None)
def dismiss(
    request: Request,
    session: SessionDep,
    kind: Annotated[str, Form()],
    key: Annotated[str, Form()],
    month: Annotated[str | None, Form()] = None,
    suggest: Annotated[str | None, Form()] = None,
) -> Response:
    """Mark a recommendation or subscription "Not relevant" until its amount changes."""
    try:
        entry = insights.dismiss(session, kind, key, month or None)
    except RecommendationNotFoundError as error:
        raise HTTPException(status_code=404) from error
    if not _is_htmx(request):
        return RedirectResponse(_month_url(month or None, suggest=suggest == "1"), status_code=303)
    return _render_fragments(request, session, month or None, entry, suggest=suggest == "1")


@router.post(PAGE_PATH + "/dismiss/undo", response_model=None)
def undo_dismiss(
    request: Request,
    session: SessionDep,
    kind: Annotated[str, Form()],
    key: Annotated[str, Form()],
    month: Annotated[str | None, Form()] = None,
    suggest: Annotated[str | None, Form()] = None,
) -> Response:
    """Bring a dismissed entry back."""
    try:
        insights.undismiss(session, kind, key)
    except RecommendationNotFoundError as error:
        raise HTTPException(status_code=404) from error
    if not _is_htmx(request):
        return RedirectResponse(_month_url(month or None, suggest=suggest == "1"), status_code=303)
    return _render_fragments(request, session, month or None, None, suggest=suggest == "1")
