"""Editing the rules on the Categories & Rules page: learned rules (edit, delete) and the shipped
starter rules (turn off and on)."""

from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import RuleNotFoundError, SpendTrackerError
from spend_tracker.services import categories, rules
from spend_tracker.services.session import Session
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.routes.categories import is_htmx, redirect_after, safe_next
from spend_tracker.web.templating import templates

router = APIRouter()


def _number(text: str | None) -> int:
    try:
        return int(text) if text else 0
    except ValueError:
        return 0


# -- edit a learned rule ------------------------------------------------------------------------


def _render_edit(
    request: Request,
    session: Session,
    rule: rules.LearnedRuleDetail,
    *,
    next_url: str,
    keyword: str,
    selected: int,
    error: str = "",
    question: rules.RulePreview | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """The edit form (or its question): the drawer fragment for HTMX, the full page otherwise."""
    in_drawer = is_htmx(request)
    return templates.TemplateResponse(
        request,
        "categories/_rule_drawer.html" if in_drawer else "categories/rule_edit.html",
        {
            "active": "categories",
            "rule": rule,
            "choices": categories.category_choices(session),
            "selected": selected,
            "keyword": keyword,
            "error": error,
            "question": question,
            "next_url": next_url,
            "in_drawer": in_drawer,
        },
        status_code=status_code,
    )


def _learned_or_404(session: Session, rule_id: int) -> rules.LearnedRuleDetail:
    try:
        return rules.get_learned(session, rule_id)
    except RuleNotFoundError as error:
        raise HTTPException(status_code=404) from error


@router.get("/categories/rules/{rule_id:int}/edit", response_class=HTMLResponse)
def rule_edit_page(
    request: Request,
    session: SessionDep,
    rule_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    rule = _learned_or_404(session, rule_id)
    return _render_edit(
        request,
        session,
        rule,
        next_url=safe_next(next_url),
        keyword=rule.value,
        selected=rule.category_id,
    )


@router.post("/categories/rules/{rule_id:int}/edit", response_model=None)
def rule_edit_save(
    request: Request,
    session: SessionDep,
    rule_id: int,
    category_id: Annotated[str, Form()] = "",
    keyword: Annotated[str, Form()] = "",
    confirmed: Annotated[str | None, Form()] = None,
    recategorise: Annotated[str | None, Form()] = None,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    """Step 1 (no ``confirmed``) checks the edit and asks about the past transactions; step 2 saves
    it with the answer. Nothing is saved before step 2."""
    destination = safe_next(next_url)
    rule = _learned_or_404(session, rule_id)
    chosen = _number(category_id)
    try:
        if confirmed is not None:
            rules.save_rule_edit(
                session,
                rule_id,
                category_id=chosen,
                keyword=keyword,
                recategorise=recategorise == "yes",
            )
            return redirect_after(request, destination)
        preview = rules.preview_rule_edit(session, rule_id, category_id=chosen, keyword=keyword)
    except SpendTrackerError as error:
        return _render_edit(
            request,
            session,
            rule,
            next_url=destination,
            keyword=keyword,
            selected=chosen,
            error=error.message,
            status_code=400,
        )
    if not preview.changed:
        return redirect_after(request, destination)
    return _render_edit(
        request,
        session,
        rule,
        next_url=destination,
        keyword=keyword,
        selected=chosen,
        question=preview,
    )


# -- delete a learned rule ----------------------------------------------------------------------


@router.get("/categories/rules/{rule_id:int}/delete", response_class=HTMLResponse)
def rule_delete_page(
    request: Request,
    session: SessionDep,
    rule_id: int,
    next_url: Annotated[str | None, Query(alias="next")] = None,
) -> HTMLResponse:
    rule = _learned_or_404(session, rule_id)
    in_dialog = is_htmx(request)
    return templates.TemplateResponse(
        request,
        "categories/_rule_delete_dialog.html" if in_dialog else "categories/rule_delete.html",
        {"active": "categories", "rule": rule, "next_url": safe_next(next_url)},
    )


@router.post("/categories/rules/{rule_id:int}/delete", response_model=None)
def rule_delete_save(
    session: SessionDep,
    rule_id: int,
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    try:
        rules.delete_learned_rule(session, rule_id)
    except RuleNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(safe_next(next_url), status_code=303)


# -- starter rules ------------------------------------------------------------------------------


@router.post("/categories/rules/starter/{key}/enabled", response_model=None)
def starter_enabled(
    session: SessionDep,
    key: str,
    enabled: Annotated[str, Form()] = "",
    next_url: Annotated[str, Form(alias="next")] = "",
) -> Response:
    if enabled not in ("true", "false"):
        raise HTTPException(status_code=400)
    try:
        rules.set_starter_enabled(session, key, enabled == "true")
    except RuleNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(safe_next(next_url), status_code=303)
