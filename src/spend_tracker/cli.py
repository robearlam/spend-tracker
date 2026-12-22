"""The ``spend-tracker`` console script."""

import argparse
import getpass
import logging
import sys

import uvicorn

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.db.engine import SessionFactory, make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.domain.errors import NoAccountError, SpendTrackerError
from spend_tracker.services import auth
from spend_tracker.version import get_version


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spend-tracker", description="Spend Tracker")
    parser.add_argument("--version", action="version", version=f"spend-tracker {get_version()}")
    subcommands = parser.add_subparsers(dest="command", required=True)

    serve = subcommands.add_parser("serve", help="run migrations, then start the web server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=7736)

    subcommands.add_parser("migrate", help="run database migrations and exit")

    reset = subcommands.add_parser(
        "reset-password",
        help="set a new password, clear the login lockout and log every session out",
    )
    reset.add_argument(
        "--username", action="store_true", help="also print the account's username first"
    )
    return parser


def _reset_password(settings: Settings, show_username: bool) -> int:
    """Prompt for a new password and set it. Nothing typed is ever printed or logged."""
    engine = make_engine(settings.database_path)
    try:
        upgrade_head(engine)
        with SessionFactory(engine)() as session:
            username = auth.account_username(session)
            if username is None:
                print(NoAccountError().message, file=sys.stderr)
                return 1
            if show_username:
                print(f"Username: {username}")
            new = getpass.getpass("New password: ")
            confirm = getpass.getpass("Confirm new password: ")
            try:
                auth.reset_password(session, new, confirm)
            except SpendTrackerError as error:
                print(error.message, file=sys.stderr)
                return 1
    finally:
        engine.dispose()
    print("Password reset. All sessions have been logged out.")
    return 0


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

    if args.command == "reset-password":
        return _reset_password(settings, args.username)

    uvicorn.run(create_app(settings), host=args.host, port=args.port)
    return 0
