"""First-run account creation: ``/setup`` exists until the one account does."""

from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.currencies import (
    CURRENCIES,
    DATE_FORMATS,
    DEFAULT_CURRENCY,
    currency_label,
    default_date_format,
)
from spend_tracker.domain.errors import AccountExistsError, InvalidAccountDetailsError
from spend_tracker.services import auth
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()

# (value, label, attributes) for the two selects; each currency carries the date format it suggests.
CURRENCY_OPTIONS = [
    (
        currency.code,
        currency_label(currency),
        {"data-date-format": default_date_format(currency.code)},
    )
    for currency in CURRENCIES
]
DATE_FORMAT_OPTIONS: list[tuple[str, str, dict[str, str]]] = [
    (date_format, date_format, {}) for date_format in DATE_FORMATS
]


def _render(
    request: Request,
    values: dict[str, str],
    errors: dict[str, str],
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "auth/setup.html",
        {
            "values": values,
            "errors": errors,
            "currency_options": CURRENCY_OPTIONS,
            "date_format_options": DATE_FORMAT_OPTIONS,
        },
        status_code=status_code,
    )


@router.get("/setup", response_class=HTMLResponse)
def setup_form(request: Request, session: SessionDep) -> HTMLResponse:
    if auth.account_exists(session):
        raise HTTPException(status_code=404)
    values = {
        "username": "",
        "currency": DEFAULT_CURRENCY,
        "date_format": default_date_format(DEFAULT_CURRENCY),
        "date_format_set_by_user": "",
    }
    return _render(request, values, {})


@router.post("/setup", response_model=None)
def create_account(
    request: Request,
    session: SessionDep,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    confirm_password: Annotated[str, Form()] = "",
    currency: Annotated[str, Form()] = "",
    date_format: Annotated[str, Form()] = "",
    date_format_set_by_user: Annotated[str, Form()] = "",
) -> Response:
    try:
        auth.create_account(
            session,
            username=username,
            password=password,
            confirm_password=confirm_password,
            currency=currency,
            date_format=date_format,
            date_format_set_by_user=date_format_set_by_user == "true",
        )
    except AccountExistsError as error:
        raise HTTPException(status_code=404) from error
    except InvalidAccountDetailsError as error:
        values = {
            "username": username,
            "currency": currency,
            "date_format": date_format,
            "date_format_set_by_user": "true" if date_format_set_by_user == "true" else "",
        }
        return _render(request, values, error.field_errors, status_code=400)
    request.app.state.account_exists = True
    return RedirectResponse("/login", status_code=303)
