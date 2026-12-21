"""The Review page: flagged payments that have not been reviewed yet, and what a card can do."""

import json
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import SpendTrackerError, TransactionNotFoundError
from spend_tracker.services import imports, review
from spend_tracker.services.session import Session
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


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def _id_or_none(text: str | None) -> int | None:
    """``text`` as a category id; blank or not a number means "none chosen"."""
    try:
        return int(text) if text else None
    except ValueError:
        return None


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


def _list_state(left_on_page: int, result: review.CardResult) -> str:
    """What the list needs once cards have left: nothing, the empty state, or a pointer onward."""
    if left_on_page > 0:
        return ""
    return "empty" if result.remaining == 0 else "reload"


@router.post(REVIEW_PATH + "/{transaction_id}", response_model=None)
def review_save(
    request: Request,
    session: SessionDep,
    transaction_id: int,
    category_id: Annotated[str, Form()] = "",
    note: Annotated[str | None, Form()] = None,
    note_included: Annotated[str | None, Form()] = None,
    reviewed: Annotated[str | None, Form()] = None,
    remember_rule: Annotated[str | None, Form()] = None,
    rule_keyword: Annotated[str, Form()] = "",
    page: Annotated[str | None, Form()] = None,
) -> Response:
    settings = imports.display_settings(session)
    page_number = _number(page)
    # FastAPI reads an empty form value as missing, so the card says it sent the note field
    # (``note_included``): then an empty note means "clear it", and no field at all "keep it".
    note = (note or "") if note_included is not None else note
    chosen = _id_or_none(category_id)
    snapshot = review.page_snapshot(session, page_number)
    try:
        result = review.update_card(
            session,
            request.app.state.clock,
            transaction_id,
            category_id=chosen,
            note=note,
            reviewed=reviewed is not None,
            remember_rule=remember_rule is not None,
            rule_keyword=rule_keyword,
        )
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except SpendTrackerError as error:
        card = review.review_card(session, settings.currency, transaction_id)
        shown = card.item.category_id
        if chosen is not None:
            shown = chosen if chosen in {c.id for c in card.categories} else 0
        typed = {
            "category_id": shown,
            "note": card.item.note if note is None else note,
            "keyword": rule_keyword,
            "remember": remember_rule is not None,
            "error": error.message,
        }
        return _render_card(request, session, card, settings, page_number, typed, status_code=400)

    if not _is_htmx(request):
        return RedirectResponse(_page_url(page_number), status_code=303)
    if not result.reviewed:
        card = review.review_card(session, settings.currency, transaction_id)
        return _render_card(request, session, card, settings, page_number, None)
    siblings = review.sibling_changes(session, snapshot, transaction_id)
    others = [id_ for id_ in snapshot.ids if id_ != transaction_id]
    left_on_page = len(others) - len(siblings.removed)
    changed_cards = [
        review.review_card(session, settings.currency, id_) for id_ in siblings.changed
    ]
    response = templates.TemplateResponse(
        request,
        "review/_reviewed.html",
        {
            "summary": result.summary,
            "transaction_id": transaction_id,
            "currency": settings.currency,
            "date_format": settings.date_format,
            "page_number": page_number,
            "removed_ids": siblings.removed,
            "changed_cards": changed_cards,
            "reload_url": _page_url(page_number),
            "list_state": _list_state(left_on_page, result),
        },
    )
    response.headers["HX-Trigger"] = json.dumps({"review-changed": {"count": result.remaining}})
    return response


def _render_card(
    request: Request,
    session: Session,
    card: review.ReviewCard,
    settings: imports.DisplaySettings,
    page_number: int,
    typed: dict[str, object] | None,
    *,
    status_code: int = 200,
) -> HTMLResponse:
    """One card: the fragment for HTMX, the whole page (with this card's refusal) otherwise."""
    if _is_htmx(request):
        return templates.TemplateResponse(
            request,
            "review/_card.html",
            {
                "item": card.item,
                "categories": card.categories,
                "currency": settings.currency,
                "date_format": settings.date_format,
                "page_number": page_number,
                "card_form": typed,
            },
            status_code=status_code,
        )
    listing = review.review_items(session, settings.currency, page_number)
    return templates.TemplateResponse(
        request,
        "review/index.html",
        {
            "active": "review",
            "listing": listing,
            "page_url": _page_url,
            "currency": settings.currency,
            "date_format": settings.date_format,
            "card_forms": {card.item.id: typed} if typed is not None else {},
        },
        status_code=status_code,
    )


@router.post(REVIEW_PATH + "/{transaction_id}/undo", response_model=None)
def review_undo(request: Request, session: SessionDep, transaction_id: int) -> Response:
    try:
        review.undo_reviewed(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    if _is_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": REVIEW_PATH})
    return RedirectResponse(REVIEW_PATH, status_code=303)
