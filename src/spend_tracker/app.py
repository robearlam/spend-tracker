"""Composition root: the only place real adapters are wired together."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from spend_tracker.config import Settings
from spend_tracker.db.engine import SessionFactory, make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.services.clock import SystemClock
from spend_tracker.services.ports import Clock
from spend_tracker.web.middleware import SecurityHeadersMiddleware
from spend_tracker.web.routes import dashboard, health
from spend_tracker.web.templating import STATIC_DIR

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, *, clock: Clock | None = None) -> FastAPI:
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
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.clock = clock or SystemClock()
    app.state.session_factory = SessionFactory(engine)

    app.add_middleware(SecurityHeadersMiddleware)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(health.router)
    app.include_router(dashboard.router)
    return app
