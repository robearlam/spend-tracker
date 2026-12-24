"""The transactions list (one timeframe at a time, with search, filters and paging) and the edit,
revert, hide and delete routes, and the "Show hidden" view with Unhide."""

from dataclasses import dataclass, field, replace
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import (
    InvalidTransactionError,
    SpendTrackerError,
    TransactionNotFoundError,
)
from spend_tracker.domain.periods import PeriodParams
from spend_tracker.services import hidden, imports, transactions
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.redirects import same_site_path
from spend_tracker.web.templating import templates

router = APIRouter()


def _number(text: str | None, default: int | None) -> int | None:
    """``text`` as an integer, or ``default`` when it is missing or not a number."""
    try:
        return int(text) if text is not None else default
    except ValueError:
        return default


@dataclass(frozen=True, slots=True)
class Links:
    """The URLs of the page being shown, each keeping the timeframe and filters it is not
    changing."""

    listing: transactions.TransactionList

    def _url(self, timeframe: PeriodParams, page: int = 1, *, keep_filters: bool = True) -> str:
        listing = self.listing
        params = list(timeframe)
        if keep_filters:
            if listing.search:
                params.append(("q", listing.search))
            if listing.category_id is not None:
                params.append(("category", str(listing.category_id)))
            if listing.kind is not None:
                params.append(("type", listing.kind))
        if page > 1:
            params.append(("page", str(page)))
        return f"/transactions?{urlencode(params)}"

    @property
    def _shown(self) -> PeriodParams:
        return self.listing.timeframe.params if self.listing.timeframe else ()

    def to(self, timeframe: PeriodParams) -> str:
        """Another timeframe, same filters, first page."""
        return self._url(timeframe)

    def page(self, number: int) -> str:
        """Another page of this timeframe and these filters."""
        return self._url(self._shown, number)

    def cleared(self) -> str:
        """This timeframe with every filter removed."""
        return self._url(self._shown, keep_filters=False)


LIST_PATH = "/transactions"


@router.get("/transactions", response_class=HTMLResponse)
def transactions_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    q: Annotated[str, Query()] = "",
    category: Annotated[str | None, Query()] = None,
    kind: Annotated[str | None, Query(alias="type")] = None,
    page: Annotated[str | None, Query()] = None,
    week: Annotated[str | None, Query()] = None,
    year: Annotated[str | None, Query()] = None,
    date_from: Annotated[str | None, Query(alias="from")] = None,
    date_to: Annotated[str | None, Query(alias="to")] = None,
    shown_from: Annotated[str | None, Query()] = None,
    shown_to: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    listing = transactions.list_transactions(
        session,
        month=month,
        search=q,
        category_id=_number(category, None),
        kind=kind,
        page=_number(page, 1) or 1,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    settings = imports.display_settings(session)
    links = Links(listing)
    return templates.TemplateResponse(
        request,
        "transactions/index.html",
        {
            "active": "transactions",
            "selected_month": listing.month or "",
            "listing": listing,
            "links": links,
            # Where the edit drawer returns to: the canonical address of the listed page.
            "current_url": links.page(listing.pagination.page) if listing.timeframe else LIST_PATH,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


# -- the edit drawer ----------------------------------------------------------------------------


def _safe_next(value: str | None) -> str:
    """Where to go after the drawer: a transactions URL on this site, else the list itself."""
    return same_site_path(value, LIST_PATH)


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


@dataclass(frozen=True, slots=True)
class RenameQuestion:
    """ "Rename all N transactions from X, and future ones, to Y?" waiting for an answer."""

    current: str
    new: str
    count: int


@dataclass(frozen=True, slots=True)
class EditFormValues:
    """What the edit form shows: the user's own typing after a refusal, else the saved values."""

    date: str
    amount: str
    type: str
    merchant: str
    category_id: int
    note: str
    keyword: str
    remember: bool
    field_errors: dict[str, str] = field(default_factory=dict)
    error: str = ""
    rename: RenameQuestion | None = None


def _saved_values(view: transactions.EditView) -> EditFormValues:
    return EditFormValues(
        date=view.date_text,
        amount=view.amount_text,
        type=view.type,
        merchant=view.merchant,
        category_id=view.category_id,
        note=view.note,
        keyword=view.merchant,
        remember=True,
    )


def _render_edit(
    request: Request,
    session: Session,
    view: transactions.EditView,
    form: EditFormValues,
    *,
    next_url: str,
    status_code: int = 200,
) -> HTMLResponse:
    """The edit form: the drawer fragment for HTMX, the full page otherwise."""
    settings = imports.display_settings(session)
    in_drawer = _is_htmx(request)
    return templates.TemplateResponse(
        request,
        "transactions/_edit_drawer.html" if in_drawer else "transactions/edit.html",
        {
            "active": "transactions",
            "view": view,
            "form": form,
            "next_url": next_url,
            "in_drawer": in_drawer,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
        status_code=status_code,
    )


def _leave(request: Request, destination: str) -> Response:
    """Send the browser on: ``HX-Redirect`` for an HTMX form, a 303 for a plain one."""
    if _is_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303)


@router.get("/transactions/{transaction_id}/edit", response_class=HTMLResponse)
def edit_page(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    try:
        view = transactions.get_edit_view(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _render_edit(request, session, view, _saved_values(view), next_url=_safe_next(next_url))


@router.post("/transactions/{transaction_id}/edit", response_model=None)
def edit_save(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
    category_id: Annotated[str, Form()] = "",
    note: Annotated[str | None, Form()] = None,
    note_included: Annotated[str | None, Form()] = None,
    remember_rule: Annotated[str | None, Form()] = None,
    rule_keyword: Annotated[str, Form()] = "",
    details_included: Annotated[str | None, Form()] = None,
    date: Annotated[str, Form()] = "",
    amount: Annotated[str, Form()] = "",
    kind: Annotated[str, Form(alias="type")] = "",
    merchant: Annotated[str, Form()] = "",
    rename: Annotated[str | None, Form()] = None,
) -> Response:
    destination = _safe_next(next_url)
    # FastAPI reads an empty form value as missing, so the drawer says it sent the note field
    # (``note_included``) and the detail fields (``details_included``): then an empty value means
    # "clear it" (or "refuse it"), and no field at all means "keep it".
    note = (note or "") if note_included is not None else note
    details = (
        transactions.EditDetails(date=date, amount=amount, type=kind, merchant=merchant)
        if details_included is not None
        else None
    )
    answer = rename if rename in ("all", "one") else None
    try:
        transactions.save_edit(
            session,
            request.app.state.clock,
            transaction_id,
            category_id=_number(category_id, None) or 0,
            note=note,
            remember_rule=remember_rule is not None,
            rule_keyword=rule_keyword,
            details=details,
            rename=answer,
        )
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except SpendTrackerError as error:
        view = transactions.get_edit_view(session, transaction_id)
        saved = _saved_values(view)
        chosen = _number(category_id, None)
        if chosen is None:
            shown_category = view.category_id  # nothing was sent: keep the saved one
        elif chosen in {c.id for c in view.categories}:
            shown_category = chosen
        else:
            shown_category = 0  # a category that is gone: the form asks again (empty choice)
        typed = EditFormValues(
            date=date if details is not None else saved.date,
            amount=amount if details is not None else saved.amount,
            type=kind if details is not None else saved.type,
            merchant=merchant if details is not None else saved.merchant,
            category_id=shown_category,
            note=view.note if note is None else note,
            keyword=rule_keyword,
            remember=remember_rule is not None,
        )
        if isinstance(error, transactions.RenameNeedsAnswerError):
            question = RenameQuestion(error.current, error.new, error.count)
            return _render_edit(
                request,
                session,
                view,
                replace(typed, rename=question),
                next_url=destination,
            )
        field_errors = error.field_errors if isinstance(error, InvalidTransactionError) else {}
        message = "" if field_errors else error.message
        return _render_edit(
            request,
            session,
            view,
            replace(typed, field_errors=field_errors, error=message),
            next_url=destination,
            status_code=400,
        )
    return _leave(request, destination)


@router.post("/transactions/{transaction_id}/revert", response_model=None)
def revert(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        transactions.revert_edit(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _leave(request, _safe_next(next_url))


# -- hide ---------------------------------------------------------------------------------------


@router.post("/transactions/{transaction_id:int}/hide", response_model=None)
def hide_save(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        hidden.hide(session, [transaction_id])
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _leave(request, _safe_next(next_url))


# -- hidden transactions ------------------------------------------------------------------------


def _hidden_url(page: int) -> str:
    """The "Show hidden" view at ``page``."""
    return f"/transactions/hidden?page={page}" if page > 1 else "/transactions/hidden"


@router.get("/transactions/hidden", response_class=HTMLResponse)
def hidden_page(
    request: Request,
    session: SessionDep,
    page: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    listing = hidden.list_hidden(session, _number(page, 1) or 1)
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "transactions/hidden.html",
        {
            "active": "transactions",
            "listing": listing,
            "page_url": _hidden_url,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


@router.post("/transactions/{transaction_id:int}/unhide", response_model=None)
def unhide_save(
    session: SessionDep,
    transaction_id: int,
    page: Annotated[str | None, Form()] = None,
) -> Response:
    try:
        hidden.unhide(session, [transaction_id])
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(_hidden_url(_number(page, 1) or 1), status_code=303)


# -- delete -------------------------------------------------------------------------------------


@router.get("/transactions/{transaction_id}/delete", response_class=HTMLResponse)
def delete_page(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    try:
        prompt = transactions.get_delete_prompt(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    settings = imports.display_settings(session)
    in_dialog = _is_htmx(request)
    return templates.TemplateResponse(
        request,
        "transactions/_delete_dialog.html" if in_dialog else "transactions/delete.html",
        {
            "active": "transactions",
            "prompt": prompt,
            "next_url": _safe_next(next_url),
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


@router.post("/transactions/{transaction_id}/delete", response_model=None)
def delete_save(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        transactions.delete_transaction(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _leave(request, _safe_next(next_url))
