"""The Review page: flagged payments that have not been reviewed yet, and what a card can do."""

import json
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import SpendTrackerError, TransactionNotFoundError
from spend_tracker.services import hidden, imports, review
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


def _list_state(left_on_page: int, remaining: int) -> str:
    """What the list needs once cards have left: nothing, the empty state, or a pointer onward."""
    if left_on_page > 0:
        return ""
    return "empty" if remaining == 0 else "reload"


def _ids(text: str) -> list[int]:
    """The transaction ids in a group form's ``1.2.3``; anything else is ignored."""
    parts = (part for part in text.split(".") if part.isascii() and part.isdigit())
    return list(dict.fromkeys(int(part) for part in parts if len(part) <= 18))


def _typed(
    card: review.ReviewCard,
    chosen: int | None,
    note: str | None,
    keyword: str,
    remember: bool,
    error: str,
) -> dict[str, object]:
    """What a refused card shows again: the values as the person sent them."""
    shown = card.item.category_id
    if chosen is not None:
        shown = chosen if chosen in {c.id for c in card.categories} else 0
    return {
        "category_id": shown,
        "note": card.item.note if note is None else note,
        "keyword": keyword,
        "remember": remember,
        "error": error,
    }


@router.post(REVIEW_PATH + "/group", response_model=None)
def review_group_save(
    request: Request,
    session: SessionDep,
    transaction_ids: Annotated[str, Form()] = "",
    category_id: Annotated[str, Form()] = "",
    note: Annotated[str | None, Form()] = None,
    note_included: Annotated[str | None, Form()] = None,
    reviewed: Annotated[str | None, Form()] = None,
    remember_rule: Annotated[str | None, Form()] = None,
    rule_keyword: Annotated[str, Form()] = "",
    page: Annotated[str | None, Form()] = None,
) -> Response:
    # Declared before the single card's route, whose integer path would refuse "group".
    settings = imports.display_settings(session)
    page_number = _number(page)
    ids = _ids(transaction_ids)
    note = (note or "") if note_included is not None else note  # as for a single card
    chosen = _id_or_none(category_id)
    snapshot = review.page_snapshot(session, page_number)
    try:
        result = review.update_group(
            session,
            request.app.state.clock,
            ids,
            category_id=chosen,
            note=note,
            reviewed=reviewed is not None,
            remember_rule=remember_rule is not None,
            rule_keyword=rule_keyword,
        )
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except SpendTrackerError as error:
        card = review.card_of(session, settings.currency, ids)
        typed = _typed(
            card, chosen, note, rule_keyword, remember_rule is not None, error.message
        ) | {"note_included": note_included or ""}
        return _render_card(request, session, card, settings, page_number, typed, status_code=400)

    if not _is_htmx(request):
        return RedirectResponse(_page_url(page_number), status_code=303)
    if not result.reviewed:
        card = review.card_of(session, settings.currency, ids)
        return _render_card(request, session, card, settings, page_number, None)
    return _render_reviewed(
        request,
        session,
        settings,
        page_number,
        snapshot,
        key=result.key,
        remaining=result.remaining,
        toast_template="review/_group_toast.html",
        toast={"summary": result.summary, "transaction_ids": result.transaction_ids},
    )


@router.post(REVIEW_PATH + "/group/undo", response_model=None)
def review_group_undo(
    request: Request, session: SessionDep, transaction_ids: Annotated[str, Form()] = ""
) -> Response:
    # Declared before the single card's routes too, whose integer path would refuse "group".
    try:
        review.undo_group(session, _ids(transaction_ids))
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _back_to_review(request)


@router.post(REVIEW_PATH + "/hide", response_model=None)
def review_hide(
    request: Request,
    session: SessionDep,
    transaction_ids: Annotated[str, Form()] = "",
    page: Annotated[str | None, Form()] = None,
) -> Response:
    # Declared before the single card's routes, like the group routes.
    settings = imports.display_settings(session)
    page_number = _number(page)
    snapshot = review.page_snapshot(session, page_number)  # before the rows leave
    try:
        result = hidden.hide_rows(session, _ids(transaction_ids))
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    if not _is_htmx(request):
        return RedirectResponse(_page_url(page_number), status_code=303)
    return _render_reviewed(
        request,
        session,
        settings,
        page_number,
        snapshot,
        key=result.key,
        remaining=review.unreviewed_count(session),
        toast_template="review/_hidden_toast.html",
        toast={"result": result},
    )


@router.post(REVIEW_PATH + "/hide/undo", response_model=None)
def review_hide_undo(
    request: Request, session: SessionDep, transaction_ids: Annotated[str, Form()] = ""
) -> Response:
    try:
        hidden.unhide(session, _ids(transaction_ids))
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _back_to_review(request)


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
        card = review.card_of(session, settings.currency, [transaction_id])
        typed = _typed(card, chosen, note, rule_keyword, remember_rule is not None, error.message)
        return _render_card(request, session, card, settings, page_number, typed, status_code=400)

    if not _is_htmx(request):
        return RedirectResponse(_page_url(page_number), status_code=303)
    if not result.reviewed:
        card = review.card_of(session, settings.currency, [transaction_id])
        return _render_card(request, session, card, settings, page_number, None)
    return _render_reviewed(
        request,
        session,
        settings,
        page_number,
        snapshot,
        key=result.key,
        remaining=result.remaining,
        toast_template="review/_reviewed_toast.html",
        toast={"summary": result.summary, "transaction_id": transaction_id},
    )


def _render_reviewed(
    request: Request,
    session: Session,
    settings: imports.DisplaySettings,
    page_number: int,
    snapshot: review.PageSnapshot,
    *,
    key: str,
    remaining: int,
    toast_template: str,
    toast: dict[str, object],
) -> HTMLResponse:
    """The HTMX answer to a reviewing save: the toast and every card of the page that changed."""
    changes = review.card_changes(session, settings.currency, snapshot, key)
    others = len(snapshot.cards) - (1 if key in snapshot.cards else 0)
    left_on_page = others - len(changes.removed) + (1 if changes.saved else 0)
    response = templates.TemplateResponse(
        request,
        "review/_reviewed.html",
        {
            **toast,
            "toast_template": toast_template,
            "saved": changes.saved,
            "removed_ids": changes.removed,
            "changed": changes.changed,
            "categories": changes.categories,
            "currency": settings.currency,
            "date_format": settings.date_format,
            "page_number": page_number,
            "reload_url": _page_url(page_number),
            "list_state": _list_state(left_on_page, remaining),
        },
    )
    response.headers["HX-Trigger"] = json.dumps({"review-changed": {"count": remaining}})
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
            "review/_group.html" if card.item.grouped else "review/_card.html",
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
            "card_forms": {card.item.element_id: typed} if typed is not None else {},
        },
        status_code=status_code,
    )


def _back_to_review(request: Request) -> Response:
    """The answer to an Undo: the browser loads the list again, so the cards return in place."""
    if _is_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": REVIEW_PATH})
    return RedirectResponse(REVIEW_PATH, status_code=303)


@router.post(REVIEW_PATH + "/{transaction_id}/undo", response_model=None)
def review_undo(request: Request, session: SessionDep, transaction_id: int) -> Response:
    try:
        review.undo_reviewed(session, transaction_id)
    except TransactionNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _back_to_review(request)
