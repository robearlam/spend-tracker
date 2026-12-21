"""The Categories & Rules page: the categories with their counts, and the rules that fill them.

Adding, renaming, deleting and ordering categories live here; the rule routes are in ``rules.py``.
"""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import (
    AliasNotFoundError,
    CategoryNotFoundError,
    InvalidColourError,
    OtherProtectedError,
    SpendTrackerError,
    UnknownCategoryError,
)
from spend_tracker.services import categories, imports, merchants, rules
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.redirects import same_site_path
from spend_tracker.web.templating import templates

router = APIRouter()

PAGE_PATH = "/categories"


def _number(text: str | None, default: int) -> int:
    try:
        return int(text) if text is not None else default
    except ValueError:
        return default


def safe_next(value: str | None) -> str:
    """Where to go after a change: a Categories & Rules URL on this site, else the page itself."""
    return same_site_path(value, PAGE_PATH)


def is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def redirect_after(request: Request, destination: str) -> Response:
    """Send the browser on: ``HX-Redirect`` for an HTMX form (the drawer), a 303 for a plain one."""
    if is_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303)


@dataclass(frozen=True, slots=True)
class RuleLinks:
    """The page's URLs, each keeping the search and source it is not changing."""

    listing: rules.RuleList

    def page(self, number: int) -> str:
        params: list[tuple[str, str]] = []
        if self.listing.search:
            params.append(("q", self.listing.search))
        if self.listing.source != rules.SOURCE_ALL:
            params.append(("source", self.listing.source))
        if number > 1:
            params.append(("page", str(number)))
        return PAGE_PATH + (f"?{urlencode(params)}" if params else "")

    def cleared(self) -> str:
        return PAGE_PATH


@dataclass(frozen=True, slots=True)
class BudgetEdit:
    """A budget the user typed that was refused: shown back in its field with the message."""

    category_id: int
    value: str
    error: str


def render_page(
    request: Request,
    session: Session,
    *,
    q: str = "",
    source: str = rules.SOURCE_ALL,
    page: int = 1,
    status_code: int = 200,
    add_name: str = "",
    add_colour: int | None = None,
    add_error: str = "",
    page_error: str = "",
    budget_edit: BudgetEdit | None = None,
) -> HTMLResponse:
    """The whole page. A refused change shows its message here with a 400."""
    listing = rules.list_rules(session, search=q, source=source, page=page)
    settings = imports.display_settings(session)
    links = RuleLinks(listing)
    return templates.TemplateResponse(
        request,
        "categories/index.html",
        {
            "active": "categories",
            "category_rows": categories.list_categories(session),
            "aliases": merchants.list_aliases(session),
            "listing": listing,
            "links": links,
            "date_format": settings.date_format,
            "currency": settings.currency,
            "budget_edit": budget_edit,
            # Every change returns here, to the same search, source and (clamped) page.
            "current_url": links.page(listing.pagination.page),
            "add_name": add_name,
            "add_colour": add_colour or categories.suggested_colour_index(session),
            "add_error": add_error,
            "page_error": page_error,
        },
        status_code=status_code,
    )


def other_protected(request: Request, session: Session, error: OtherProtectedError) -> HTMLResponse:
    """The answer to a change to Other: a small error for an HTMX drawer or dialog (it swaps into
    its own target), the whole page with the message otherwise. Always 400."""
    if is_htmx(request):
        return templates.TemplateResponse(
            request, "categories/_error.html", {"error": error.message}, status_code=400
        )
    return render_page(request, session, status_code=400, page_error=error.message)


@router.get("/categories", response_class=HTMLResponse)
def categories_page(
    request: Request,
    session: SessionDep,
    q: Annotated[str, Query()] = "",
    source: Annotated[str, Query()] = rules.SOURCE_ALL,
    page: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    return render_page(request, session, q=q, source=source, page=_number(page, 1))


# -- add ----------------------------------------------------------------------------------------


@router.post("/categories", response_model=None)
def add_category(
    request: Request,
    session: SessionDep,
    name: Annotated[str, Form()] = "",
    colour_index: Annotated[str | None, Form()] = None,
) -> Response:
    # An empty or missing colour (no JavaScript, or the field left out) means the pre-chosen one;
    # anything that is not a number is asked about, not guessed.
    colour = None if not colour_index else _number(colour_index, 0)
    try:
        categories.add_category(session, name, colour)
    except SpendTrackerError as error:
        return render_page(
            request,
            session,
            status_code=400,
            add_name=name,
            add_colour=colour,
            add_error=error.message,
        )
    return RedirectResponse(PAGE_PATH, status_code=303)


# -- merchant aliases ---------------------------------------------------------------------------


@router.post("/categories/aliases/{alias_id}/delete", response_model=None)
def delete_alias(
    session: SessionDep,
    alias_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        merchants.delete_alias(session, alias_id)
    except AliasNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(safe_next(next_url), status_code=303)


# -- order (declared before the ``{category_id}`` routes) ----------------------------------------


@router.post("/categories/reorder", response_model=None)
def reorder(
    session: SessionDep,
    category_id: Annotated[list[str] | None, Form()] = None,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    ordered = [int(text) for text in category_id or [] if text.isdecimal()]
    categories.reorder_categories(session, ordered)
    return RedirectResponse(safe_next(next_url), status_code=303)


@router.post("/categories/{category_id:int}/move", response_model=None)
def move(
    request: Request,
    session: SessionDep,
    category_id: int,
    direction: Annotated[str, Form()] = "",
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        categories.move_category(session, category_id, direction)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except OtherProtectedError as error:
        return other_protected(request, session, error)
    return RedirectResponse(safe_next(next_url), status_code=303)


# -- rename and recolour ------------------------------------------------------------------------


def _render_edit(
    request: Request,
    category: categories.CategoryChoice,
    *,
    next_url: str,
    name: str,
    colour: int,
    error: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """The edit form: the drawer fragment for HTMX, the full page otherwise."""
    in_drawer = is_htmx(request)
    return templates.TemplateResponse(
        request,
        "categories/_edit_drawer.html" if in_drawer else "categories/edit.html",
        {
            "active": "categories",
            "category": category,
            "name": name,
            "colour": colour,
            "error": error,
            "next_url": next_url,
            "in_drawer": in_drawer,
        },
        status_code=status_code,
    )


@router.get("/categories/{category_id:int}/edit", response_class=HTMLResponse)
def edit_page(
    request: Request,
    session: SessionDep,
    category_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    try:
        category = categories.get_editable_category(session, category_id)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except OtherProtectedError as error:
        return other_protected(request, session, error)
    return _render_edit(
        request,
        category,
        next_url=safe_next(next_url),
        name=category.name,
        colour=category.colour_index,
    )


@router.post("/categories/{category_id:int}/edit", response_model=None)
def edit_save(
    request: Request,
    session: SessionDep,
    category_id: int,
    name: Annotated[str, Form()] = "",
    colour_index: Annotated[str | None, Form()] = None,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    destination = safe_next(next_url)
    try:
        current = categories.get_editable_category(session, category_id)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except OtherProtectedError as error:
        return other_protected(request, session, error)
    # An empty or missing colour keeps the current one (no JavaScript); a non-number is refused.
    colour = current.colour_index
    if colour_index:
        try:
            colour = int(colour_index)
        except ValueError:
            return _render_edit(
                request,
                current,
                next_url=destination,
                name=name,
                colour=current.colour_index,
                error=InvalidColourError().message,
                status_code=400,
            )
    try:
        categories.update_category(session, category_id, name, colour)
    except SpendTrackerError as error:
        return _render_edit(
            request,
            current,
            next_url=destination,
            name=name,
            colour=colour,
            error=error.message,
            status_code=400,
        )
    return redirect_after(request, destination)


# -- delete -------------------------------------------------------------------------------------


def _render_delete(
    request: Request,
    prompt: categories.DeletePrompt,
    *,
    next_url: str,
    selected: int,
    error: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """The delete question: the dialog fragment for HTMX, the full page otherwise."""
    in_dialog = is_htmx(request)
    target_ids = {target.id for target in prompt.targets}
    return templates.TemplateResponse(
        request,
        "categories/_delete_dialog.html" if in_dialog else "categories/delete.html",
        {
            "active": "categories",
            "prompt": prompt,
            "selected": selected if selected in target_ids else prompt.other_id,
            "error": error,
            "next_url": next_url,
        },
        status_code=status_code,
    )


@router.get("/categories/{category_id:int}/delete", response_class=HTMLResponse)
def delete_page(
    request: Request,
    session: SessionDep,
    category_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    try:
        prompt = categories.delete_prompt(session, category_id)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except OtherProtectedError as error:
        return other_protected(request, session, error)
    return _render_delete(request, prompt, next_url=safe_next(next_url), selected=prompt.other_id)


@router.post("/categories/{category_id:int}/delete", response_model=None)
def delete_save(
    request: Request,
    session: SessionDep,
    category_id: int,
    move_to: Annotated[str, Form()] = "",
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    destination = safe_next(next_url)
    target = _number(move_to, 0)
    try:
        categories.delete_category(session, category_id, target)
    except CategoryNotFoundError as error:
        raise HTTPException(status_code=404) from error
    except UnknownCategoryError as error:
        # The chosen category is gone (or is the one being deleted): ask again, change nothing.
        prompt = categories.delete_prompt(session, category_id)
        return _render_delete(
            request,
            prompt,
            next_url=destination,
            selected=target,
            error=error.message,
            status_code=400,
        )
    except OtherProtectedError as error:
        return other_protected(request, session, error)
    return RedirectResponse(destination, status_code=303)
