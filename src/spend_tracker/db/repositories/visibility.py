"""The one spelling of "is this transaction hidden" (ADR-011).

A query on ``transaction`` that counts or shows rows adds ``VISIBLE``; duplicates, import deletion,
category, merchant and rule changes deliberately include hidden rows.
"""

from sqlalchemy import ColumnElement

from spend_tracker.db.models import Transaction

VISIBLE: ColumnElement[bool] = Transaction.hidden.is_(False)
HIDDEN: ColumnElement[bool] = Transaction.hidden.is_(True)
