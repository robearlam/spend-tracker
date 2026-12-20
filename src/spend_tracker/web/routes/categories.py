"""The Categories & Rules page: the categories with their counts, and the rules that fill them."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from spend_tracker.services import categories, imports, rules
from spend_tracker.web.dependencies import SessionDep
from spend_tracker.web.templating import templates

router = APIRouter()


def _number(text: str | None, default: int) -> int:
    try:
        return int(text) if text is not None else default
    except ValueError:
        return default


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
        return "/categories" + (f"?{urlencode(params)}" if params else "")

    def cleared(self) -> str:
        return "/categories"


@router.get("/categories", response_class=HTMLResponse)
def categories_page(
    request: Request,
    session: SessionDep,
    q: Annotated[str, Query()] = "",
    source: Annotated[str, Query()] = rules.SOURCE_ALL,
    page: Annotated[str | None, Query()] = None,
) -> HTMLResponse:
    listing = rules.list_rules(session, search=q, source=source, page=_number(page, 1))
    settings = imports.display_settings(session)
    return templates.TemplateResponse(
        request,
        "categories/index.html",
        {
            "active": "categories",
            "category_rows": categories.list_categories(session),
            "listing": listing,
            "links": RuleLinks(listing),
            "date_format": settings.date_format,
        },
    )
