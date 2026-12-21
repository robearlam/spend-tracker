"""The Review page: flagged payments that have not been reviewed yet."""

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.services import imports, review
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()

REVIEW_PATH = "/review"


def _number(text: str | None) -> int:
    """``text`` as a page number; anything unusable is the first page."""
    try:
        return max(int(text), 1) if text is not None else 1
    except ValueError:
        return 1


def _page_url(number: int) -> str:
    return REVIEW_PATH if number <= 1 else f"{REVIEW_PATH}?page={number}"


@router.get(REVIEW_PATH, response_class=HTMLResponse)
def review_page(
    request: Request, session: SessionDep, page: Annotated[str | None, Query()] = None
) -> HTMLResponse:
    settings = imports.display_settings(session)
    listing = review.review_items(session, settings.currency, _number(page))
    return templates.TemplateResponse(
        request,
        "review/index.html",
        {
            "active": "review",
            "listing": listing,
            "page_url": _page_url,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )
