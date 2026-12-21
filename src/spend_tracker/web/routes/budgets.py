"""Budgets: save one category's monthly budget (the Categories & Rules field) and save the
suggested budgets of the Insights page in one go."""

from typing import Annotated
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.budgets import amount_text
from spend_tracker.domain.errors import (
    BudgetAmountError,
    CategoryNotFoundError,
    InvalidBudgetsError,
)
from spend_tracker.services import budgets, categories, imports
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.redirects import same_site_path
from spend_tracker.web.routes import insights as insights_routes
from spend_tracker.web.routes.categories import BudgetEdit, is_htmx, render_page, safe_next
from spend_tracker.web.templating import templates

router = APIRouter()


def _cell(
    request: Request,
    *,
    category: categories.CategoryChoice,
    currency: str,
    value: str,
    next_url: str,
    error: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """The budget field alone: what HTMX swaps in for the form that was sent."""
    return templates.TemplateResponse(
        request,
        "categories/_budget_cell.html",
        {
            "budget_category_id": category.id,
            "budget_category_name": category.name,
            "budget_value": value,
            "budget_error": error,
            "budget_next": next_url,
            "currency": currency,
        },
        status_code=status_code,
    )


@router.post("/budgets/{category_id:int}", response_model=None)
def save_budget(
    request: Request,
    session: SessionDep,
    category_id: int,
    amount: Annotated[str, Form()] = "",
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    """Set, change or (blank) clear one budget. A refused amount changes nothing: the field keeps
    what was typed and shows the message, with a 400."""
    try:
        category = categories.get_category(session, category_id)
        saved = budgets.set_budget(session, category_id, amount)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except BudgetAmountError as error:
        if is_htmx(request):
            currency = imports.display_settings(session).currency
            return _cell(
                request,
                category=category,
                currency=currency,
                value=amount,
                next_url=safe_next(next_url),
                error=error.message,
                status_code=400,
            )
        return render_page(
            request,
            session,
            status_code=400,
            budget_edit=BudgetEdit(category_id, amount, error.message),
        )
    if is_htmx(request):
        currency = imports.display_settings(session).currency
        return _cell(
            request,
            category=category,
            currency=currency,
            value=amount_text(saved) if saved is not None else "",
            next_url=safe_next(next_url),
        )
    return RedirectResponse(safe_next(next_url), status_code=303)


def _month_of(destination: str) -> str | None:
    """The ``month`` in an Insights URL, if it has one."""
    values = parse_qs(urlsplit(destination).query).get("month")
    return values[0] if values else None


_STALE_MESSAGE = "Some categories in this form no longer exist. Check the amounts and save again."
_MAX_ID_DIGITS = 18
_NO_SUCH_ID = -1


def _category_id(text: str) -> int | None:
    """A posted category id: plain ASCII digits, short enough to be a real row id."""
    if not text.isascii() or not text.isdecimal() or len(text) > _MAX_ID_DIGITS:
        return None
    return int(text)


@router.post("/budgets", response_model=None)
def save_suggested_budgets(
    request: Request,
    session: SessionDep,
    category_id: Annotated[list[str] | None, Form()] = None,
    amount: Annotated[list[str] | None, Form()] = None,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    """Save the Suggest budgets form. Blank rows are skipped; if any row is wrong nothing is saved
    and the form comes back (a 400) with every typed value and the message under the bad field."""
    destination = same_site_path(next_url, insights_routes.PAGE_PATH)
    entries: list[tuple[int, str]] = []
    stale = False
    for text, written in zip(category_id or [], amount or [], strict=False):
        parsed = _category_id(text)
        if parsed is not None:
            entries.append((parsed, written))
        elif written.strip():
            stale = True  # a forged or damaged id with an amount typed: never dropped silently
    typed = dict(entries)
    try:
        # A bad id with an amount makes the whole save refuse: a category id that cannot exist
        # (-1) goes along, so the service checks the real rows too and saves none of them.
        budgets.save_budgets(session, [*entries, (_NO_SUCH_ID, "1")] if stale else entries)
    except InvalidBudgetsError as error:
        unknown = CategoryNotFoundError().message
        shown = {key: message for key, message in error.errors.items() if message != unknown}
        return insights_routes.render_page(
            request,
            session,
            _month_of(destination),
            suggest=True,
            form=insights_routes.SuggestionForm(
                typed=typed,
                errors=shown,
                message=_STALE_MESSAGE if len(shown) < len(error.errors) else "",
            ),
            status_code=400,
        )
    return RedirectResponse(destination, status_code=303)
