"""The ``spend-tracker`` console script."""

import argparse
import logging
import sys

import uvicorn

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.db.engine import make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.version import get_version


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spend-tracker", description="Spend Tracker")
    parser.add_argument("--version", action="version", version=f"spend-tracker {get_version()}")
    subcommands = parser.add_subparsers(dest="command", required=True)

    serve = subcommands.add_parser("serve", help="run migrations, then start the web server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)

    subcommands.add_parser("migrate", help="run database migrations and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = Settings()
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)

    if args.command == "migrate":
        engine = make_engine(settings.database_path)
        upgrade_head(engine)
        engine.dispose()
        print("Database is up to date.")
        return 0

    uvicorn.run(create_app(settings), host=args.host, port=args.port)
    return 0
