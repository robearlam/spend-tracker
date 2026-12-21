"""Import: upload statement PDFs, check the preview, confirm or cancel."""

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import (
    CorrectionError,
    ImportNotFoundError,
    SpendTrackerError,
    UnreadablePdfError,
)
from spend_tracker.services import imports, review
from spend_tracker.services.session import Session
from spend_tracker.web import uploads
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()


def _render_upload(
    request: Request,
    session: Session,
    *,
    error: str = "",
    unreadable_names: list[str] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """The upload page, with an error (and the names of files that could not be read) if any."""
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "imports/index.html",
        {
            "active": "import",
            "error": error,
            "unreadable_names": unreadable_names or [],
            "recent": imports.recent_imports(session),
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
        status_code=status_code,
    )


@router.get("/import", response_class=HTMLResponse)
def upload_page(request: Request, session: SessionDep) -> HTMLResponse:
    return _render_upload(request, session)


@router.post("/import", response_model=None)
def upload(
    request: Request,
    session: SessionDep,
    files: Annotated[list[UploadFile | str] | None, File()] = None,
) -> Response:
    state = request.app.state
    try:
        view = imports.preview_import(
            session, state.clock, state.pdf_extractor, uploads.read_uploads(files)
        )
    except SpendTrackerError as error:
        return _render_upload(request, session, error=error.message, status_code=400)
    if view.preview_id is None:
        return _render_upload(
            request,
            session,
            error=UnreadablePdfError().message,
            unreadable_names=[file.name for file in view.files],
        )
    return RedirectResponse(f"/import/preview/{view.preview_id}", status_code=303)


@router.get("/import/preview/{preview_id}", response_class=HTMLResponse, response_model=None)
def preview_page(request: Request, session: SessionDep, preview_id: str) -> Response:
    return _render_preview(request, session, preview_id)


def _render_preview(
    request: Request,
    session: Session,
    preview_id: str,
    *,
    notice: str = "",
    notice_file: int = -1,
    status_code: int = 200,
) -> Response:
    """The preview page; a notice is shown in the section of the file it is about."""
    try:
        view = imports.get_preview(session, request.app.state.clock, preview_id)
    except SpendTrackerError as error:
        return _render_upload(request, session, error=error.message, status_code=404)
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "imports/preview.html",
        {
            "active": "import",
            "view": view,
            "notice": notice,
            "notice_file": notice_file,
            "unreadable_message": UnreadablePdfError().message,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
        status_code=status_code,
    )


@router.post("/import/correct", response_model=None)
def correct(
    request: Request,
    session: SessionDep,
    preview_id: Annotated[str, Form()] = "",
    file_index: Annotated[int, Form()] = -1,
    correction: Annotated[str, Form()] = "",
) -> Response:
    try:
        imports.correct_file(session, request.app.state.clock, preview_id, file_index, correction)
    except CorrectionError as error:
        return _render_preview(
            request,
            session,
            preview_id,
            notice=error.message,
            notice_file=file_index,
            status_code=400,
        )
    except SpendTrackerError as error:
        return _render_upload(request, session, error=error.message, status_code=404)
    except LookupError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(f"/import/preview/{preview_id}#file-{file_index}", status_code=303)


@router.post("/import/layout/clear", response_model=None)
def clear_layout(
    request: Request,
    session: SessionDep,
    preview_id: Annotated[str, Form()] = "",
    file_index: Annotated[int, Form()] = -1,
) -> Response:
    try:
        imports.clear_layout(session, request.app.state.clock, preview_id, file_index)
    except CorrectionError as error:
        return _render_preview(
            request,
            session,
            preview_id,
            notice=error.message,
            notice_file=file_index,
            status_code=400,
        )
    except SpendTrackerError as error:
        return _render_upload(request, session, error=error.message, status_code=404)
    except LookupError as error:
        raise HTTPException(status_code=404) from error
    return RedirectResponse(f"/import/preview/{preview_id}#file-{file_index}", status_code=303)


@router.post("/import/confirm", response_model=None)
def confirm(
    request: Request, session: SessionDep, preview_id: Annotated[str, Form()] = ""
) -> Response:
    try:
        batch_id = imports.confirm_import(session, request.app.state.clock, preview_id)
    except SpendTrackerError as error:
        return _render_upload(request, session, error=error.message, status_code=400)
    return RedirectResponse(f"/import/done/{batch_id}", status_code=303)


@router.post("/import/cancel", response_model=None)
def cancel(session: SessionDep, preview_id: Annotated[str, Form()] = "") -> Response:
    imports.cancel_import(session, preview_id)
    return RedirectResponse("/import", status_code=303)


# -- import history -----------------------------------------------------------------------------

HISTORY_PATH = "/import/history"
DELETED_MESSAGE = "Import deleted. You can import its statements again."


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def _leave(request: Request, destination: str) -> Response:
    """Send the browser on: ``HX-Redirect`` for an HTMX form, a 303 for a plain one."""
    if _is_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303)


@router.get("/import/history", response_class=HTMLResponse)
def history_page(request: Request, session: SessionDep, deleted: str = "") -> HTMLResponse:
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "imports/history.html",
        {
            "active": "import",
            "history": imports.import_history(session),
            "deleted_message": DELETED_MESSAGE if deleted == "1" else "",
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


@router.get("/import/history/{batch_id}/delete", response_class=HTMLResponse)
def delete_import_page(request: Request, session: SessionDep, batch_id: int) -> HTMLResponse:
    try:
        prompt = imports.get_delete_import_prompt(session, batch_id)
    except ImportNotFoundError as error:
        raise HTTPException(status_code=404) from error
    settings = imports.display_settings(session)
    in_dialog = _is_htmx(request)
    return templates.TemplateResponse(
        request,
        "imports/_delete_dialog.html" if in_dialog else "imports/delete.html",
        {
            "active": "import",
            "prompt": prompt,
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )


@router.post("/import/history/{batch_id}/delete", response_model=None)
def delete_import_save(request: Request, session: SessionDep, batch_id: int) -> Response:
    try:
        imports.delete_import(session, batch_id)
    except ImportNotFoundError as error:
        raise HTTPException(status_code=404) from error
    return _leave(request, f"{HISTORY_PATH}?deleted=1")


@router.get("/import/done/{batch_id}", response_class=HTMLResponse)
def done_page(request: Request, session: SessionDep, batch_id: int) -> HTMLResponse:
    summary = imports.get_import_summary(session, batch_id)
    if summary is None:
        raise HTTPException(status_code=404)
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "imports/done.html",
        {
            "active": "import",
            "summary": summary,
            "flags": review.batch_flag_summary(session, batch_id),
            "currency": settings.currency,
            "date_format": settings.date_format,
        },
    )
