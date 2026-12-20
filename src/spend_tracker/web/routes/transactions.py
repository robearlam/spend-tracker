"""The transactions list: one month at a time, with search, filters and paging."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.services import imports, transactions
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
    return templates.TemplateResponse(
        request,
        "transactions/index.html",
        {
            "active": "transactions",
            "selected_month": listing.month or "",
            "listing": listing,
            "links": Links(listing),
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )
