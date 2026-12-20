"""The transactions list: one month at a time, with search, filters and paging."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import SpendTrackerError, TransactionNotFoundError
from spend_tracker.services import imports, transactions
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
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
    """The URLs of the page being shown, each keeping the month and filters it is not changing."""

    listing: transactions.TransactionList

    def _url(self, month: str, page: int = 1, *, keep_filters: bool = True) -> str:
        listing = self.listing
        params: list[tuple[str, str]] = [("month", month)]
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
    def _month(self) -> str:
        return self.listing.month or transactions.ALL_MONTHS

    def month(self, month: str) -> str:
        """Another month, same filters, first page."""
        return self._url(month)

    def page(self, number: int) -> str:
        """Another page of this month and these filters."""
        return self._url(self._month, number)

    def cleared(self) -> str:
        """This month with every filter removed."""
        return self._url(self._month, keep_filters=False)


@router.get("/transactions", response_class=HTMLResponse)
def transactions_page(
    request: Request,
    session: SessionDep,
    month: Annotated[str | None, Query()] = None,
    q: Annotated[str, Query()] = "",
    category: Annotated[str | None, Query()] = None,
    kind: Annotated[str | None, Query(alias="type")] = None,
    page: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    listing = transactions.list_transactions(
        session,
        month=month,
        search=q,
        category_id=_number(category, None),
        kind=kind,
        page=_number(page, 1) or 1,
    )
    settings = imports.display_settings(session)
    here = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return templates.TemplateResponse(
        request,
        "transactions/index.html",
        {
            "active": "transactions",
            "selected_month": listing.month or "",
            "listing": listing,
            "links": Links(listing),
            "current_url": here,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


# -- the edit drawer ----------------------------------------------------------------------------

LIST_PATH = "/transactions"


def _safe_next(value: str | None) -> str:
    """Where to go after the drawer: a transactions URL on this site, else the list itself."""
    if (
        value
        and value.startswith(LIST_PATH)
        and not value.startswith("//")
        and value.isprintable()
        and "\\" not in value
    ):
        return value
    return LIST_PATH


def _render_edit(
    request: Request,
    session: Session,
    view: transactions.EditView,
    *,
    next_url: str,
    selected: int,
    note: str,
    keyword: str,
    remember: bool,
    error: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """The edit form: the drawer fragment for HTMX, the full page otherwise."""
    settings = imports.display_settings(session)
    in_drawer = request.headers.get("hx-request") == "true"
    return templates.TemplateResponse(
        request,
        "transactions/_edit_drawer.html" if in_drawer else "transactions/edit.html",
        {
            "active": "transactions",
            "view": view,
            "next_url": next_url,
            "selected": selected,
            "note": note,
            "keyword": keyword,
            "remember": remember,
            "error": error,
            "in_drawer": in_drawer,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
        status_code=status_code,
    )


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
    return _render_edit(
        request,
        session,
        view,
        next_url=_safe_next(next_url),
        selected=view.category_id,
        note=view.note,
        keyword=view.merchant,
        remember=True,
    )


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
) -> Response:
    destination = _safe_next(next_url)
    # FastAPI reads an empty form value as missing, so the drawer says it sent the note field
    # (``note_included``): then an empty note means "clear it", and no field means "keep it".
    note = (note or "") if note_included is not None else note
    try:
        transactions.save_edit(
            session,
            request.app.state.clock,
            transaction_id,
            category_id=_number(category_id, None) or 0,
            note=note,
            remember_rule=remember_rule is not None,
            rule_keyword=rule_keyword,
        )
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except SpendTrackerError as error:
        view = transactions.get_edit_view(session, transaction_id)
        return _render_edit(
            request,
            session,
            view,
            next_url=destination,
            selected=view.category_id,
            note=view.note if note is None else note,
            keyword=rule_keyword,
            remember=remember_rule is not None,
            error=error.message,
            status_code=400,
        )
    if request.headers.get("hx-request") == "true":
        return Response(status_code=200, headers={"HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303)
