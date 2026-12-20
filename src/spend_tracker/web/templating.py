"""Jinja2 environment shared by the routers."""

from pathlib import Path

from fastapi.templating import Jinja2Templates

from spend_tracker.version import get_version

WEB_DIR = Path(__file__).parent
STATIC_DIR = WEB_DIR / "static"

templates = Jinja2Templates(directory=WEB_DIR / "templates")
templates.env.globals["app_version"] = get_version()
