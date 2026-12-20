"""Request-scoped dependencies shared by the routers."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request

from spend_tracker.services.session import Session


def get_session(request: Request) -> Iterator[Session]:
    """One unit of work per request, opened from the app's session factory."""
    with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
