"""Settings: about, display preferences, change password and log out."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse

from spend_tracker.domain.errors import (
    IncorrectPasswordError,
    InvalidAccountDetailsError,
    PasswordMismatchError,
    PasswordTooLongError,
    PasswordTooShortError,
)
from spend_tracker.services import auth, export
from spend_tracker.services import settings as settings_service
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import CurrentSession, SessionDep
from spend_tracker.web.form_options import CURRENCY_OPTIONS, DATE_FORMAT_OPTIONS
from spend_tracker.web.templating import templates

router = APIRouter()

# The only ``?saved=`` values that show a message; anything else shows nothing.
SAVED_MESSAGES = {
    "display": "Settings saved",
    "password": "Password changed. Other sessions were logged out.",
}


def _render(
    request: Request,
    session: Session,
    *,
    values: dict[str, str] | None = None,
    errors: dict[str, str] | None = None,
    saved: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    view = settings_service.get_settings(session)
    if values is None:
        values = {
            "currency": view.currency,
            "date_format": view.date_format,
            "date_format_set_by_user": "true" if view.date_format_set_by_user else "",
        }
    return templates.TemplateResponse(
        request,
        "settings/index.html",
        {
            "active": "settings",
            "view": view,
            "values": values,
            "errors": errors or {},
            "saved_message": SAVED_MESSAGES.get(saved, ""),
            "currency_options": CURRENCY_OPTIONS,
            "date_format_options": DATE_FORMAT_OPTIONS,
        },
        status_code=status_code,
    )


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, session: SessionDep, saved: str = "") -> HTMLResponse:
    return _render(request, session, saved=saved)


EXPORT_FILENAME = "spend-tracker-transactions.csv"


@router.get("/settings/export.csv")
def export_csv(session: SessionDep) -> StreamingResponse:
    """Every transaction as a CSV download, streamed from the request's open session."""
    return StreamingResponse(
        export.transactions_csv(session),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{EXPORT_FILENAME}"'},
    )


@router.post("/settings", response_model=None)
def save_display(
    request: Request,
    session: SessionDep,
    currency: Annotated[str, Form()] = "",
    date_format: Annotated[str, Form()] = "",
    date_format_set_by_user: Annotated[str, Form()] = "",
) -> Response:
    flag = date_format_set_by_user == "true"
    try:
        settings_service.update_display(
            session, currency=currency, date_format=date_format, date_format_set_by_user=flag
        )
    except InvalidAccountDetailsError as error:
        values = {
            "currency": currency,
            "date_format": date_format,
            "date_format_set_by_user": "true" if flag else "",
        }
        return _render(request, session, values=values, errors=error.field_errors, status_code=400)
    return RedirectResponse("/settings?saved=display", status_code=303)


@router.post("/settings/password", response_model=None)
def change_password(
    request: Request,
    session: SessionDep,
    current: CurrentSession,
    current_password: Annotated[str, Form()] = "",
    new_password: Annotated[str, Form()] = "",
    confirm_new_password: Annotated[str, Form()] = "",
) -> Response:
    try:
        auth.change_password(
            session, current.id, current_password, new_password, confirm_new_password
        )
    except IncorrectPasswordError as error:
        errors = {"current_password": error.message}
    except (PasswordTooShortError, PasswordTooLongError) as error:
        errors = {"new_password": error.message}
    except PasswordMismatchError as error:
        errors = {"confirm_new_password": error.message}
    else:
        return RedirectResponse("/settings?saved=password", status_code=303)
    return _render(request, session, errors=errors, status_code=400)
