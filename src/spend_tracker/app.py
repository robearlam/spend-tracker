"""Composition root: the only place real adapters are wired together."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from spend_tracker.config import Settings, load_secret_key
from spend_tracker.db.engine import SessionFactory, make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.pdf.extractor import PdfplumberExtractor
from spend_tracker.services.clock import SystemClock
from spend_tracker.services.ports import Clock, PdfExtractor
from spend_tracker.version import get_version
from spend_tracker.web.dependencies import LoginRequired, login_required_handler, require_login
from spend_tracker.web.middleware import (
    CsrfMiddleware,
    SecurityHeadersMiddleware,
    SetupGateMiddleware,
)
from spend_tracker.web.routes import (
    auth,
    budgets,
    categories,
    dashboard,
    health,
    imports,
    insights,
    reporting,
    review,
    rules,
    setup,
    transactions,
)
from spend_tracker.web.routes import settings as settings_routes
from spend_tracker.web.session_middleware import SessionMiddleware
from spend_tracker.web.templating import STATIC_DIR

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    clock: Clock | None = None,
    pdf_extractor: PdfExtractor | None = None,
    version: str | None = None,
) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        upgrade_head(engine)
        logger.info("Database is up to date")
        yield
        engine.dispose()

    app = FastAPI(
        title="Spend Tracker",
        lifespan=lifespan,
        dependencies=[Depends(require_login)],
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.version = version if version is not None else get_version()
    app.state.clock = clock or SystemClock()
    app.state.pdf_extractor = pdf_extractor or PdfplumberExtractor()
    app.state.session_factory = SessionFactory(engine)
    app.state.secret_key = load_secret_key(settings)
    app.state.account_exists = False

    # add_middleware puts the last one added outermost: headers, then the session, then CSRF
    # (which needs the session to pick its token), then the setup gate.
    app.add_middleware(SetupGateMiddleware)
    app.add_middleware(CsrfMiddleware)
    app.add_middleware(SessionMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_exception_handler(LoginRequired, login_required_handler)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(health.router)
    app.include_router(setup.router)
    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(imports.router)
    app.include_router(transactions.router)
    app.include_router(budgets.router)
    app.include_router(categories.router)
    app.include_router(rules.router)
    app.include_router(insights.router)
    app.include_router(reporting.router)
    app.include_router(review.router)
    app.include_router(settings_routes.router)
    return app
