"""Settings page use cases: what the page shows, and the display preferences it saves."""

import datetime as dt
import logging
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, Transaction
from spend_tracker.db.repositories.visibility import VISIBLE
from spend_tracker.domain.currencies import DATE_FORMATS, default_date_format, is_currency
from spend_tracker.domain.errors import InvalidAccountDetailsError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SettingsView:
    username: str
    currency: str
    date_format: str
    date_format_set_by_user: bool
    transaction_count: int
    first_date: dt.date | None  # effective dates; None when there are no transactions
    last_date: dt.date | None


def get_settings(session: Session) -> SettingsView:
    """The account's display preferences and a summary of the stored transactions."""
    account = session.scalars(select(Account).limit(1)).one()
    count, first, last = session.execute(
        select(func.count(), func.min(Transaction.date), func.max(Transaction.date)).where(VISIBLE)
    ).one()
    return SettingsView(
        username=account.username,
        currency=account.currency,
        date_format=account.date_format,
        date_format_set_by_user=account.date_format_set_by_user,
        transaction_count=count,
        first_date=first,
        last_date=last,
    )


def update_display(
    session: Session, *, currency: str, date_format: str, date_format_set_by_user: bool
) -> None:
    """Save the currency and date format. Stored amounts and dates are never touched.

    ``date_format_set_by_user`` only ever turns on: a format chosen by hand stays chosen.
    """
    errors: dict[str, str] = {}
    if not is_currency(currency):
        errors["currency"] = "Choose a currency"
    if date_format not in DATE_FORMATS:
        errors["date_format"] = "Choose a date format"
    if errors:
        raise InvalidAccountDetailsError(errors)
    account = session.scalars(select(Account).limit(1)).one()
    account.currency = currency
    account.date_format = date_format
    account.date_format_set_by_user = (
        account.date_format_set_by_user
        or date_format_set_by_user
        or date_format != default_date_format(currency)
    )
    session.commit()
    logger.info("Display settings saved")
