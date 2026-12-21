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
        )
    return RedirectResponse(safe_next(next_url), status_code=303)


def _month_of(destination: str) -> str | None:
    """The ``month`` in an Insights URL, if it has one."""
    values = parse_qs(urlsplit(destination).query).get("month")
    return values[0] if values else None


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
    entries = [
        (int(text), typed)
        for text, typed in zip(category_id or [], amount or [], strict=False)
        if text.isdecimal()
    ]
    try:
        budgets.save_budgets(session, entries)
    except InvalidBudgetsError as error:
        return insights_routes.render_page(
            request,
            session,
            _month_of(destination),
            suggest=True,
            form=insights_routes.SuggestionForm(
                typed=dict(entries),
                errors=error.errors,
            ),
            status_code=400,
        )
    return RedirectResponse(destination, status_code=303)
