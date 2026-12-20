"""The skeleton's one page: the dashboard's empty state inside the shared frame."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from spend_tracker.web.templating import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "dashboard/index.html", {"active": "dashboard"})
