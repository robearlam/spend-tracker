#!/usr/bin/env python3
"""Run the statement reader on one PDF and print counts and pass/fail only.

Usage: ``uv run python scripts/reader_report.py <path> [--currency AUD] [--date-format FORMAT]``.

Nothing from the statement is ever printed: no description, amount, date, file name or path.
Exit 0 on pass, 1 on fail, 2 for a usage error or a PDF that cannot be read.
"""

import argparse
from pathlib import Path

from spend_tracker.domain.currencies import CURRENCIES, DATE_FORMATS
from spend_tracker.domain.errors import UnreadablePdfError
from spend_tracker.domain.statement_reader import ReaderOptions, read_statement
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.pdf.extractor import PdfplumberExtractor


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Report what the statement reader makes of a PDF.")
    parser.add_argument("path", type=Path)
    parser.add_argument("--currency", default="AUD", choices=[c.code for c in CURRENCIES])
    parser.add_argument("--date-format", default="DD/MM/YYYY", choices=DATE_FORMATS)
    return parser


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        content = args.path.read_bytes()
        document = PdfplumberExtractor().extract("statement.pdf", content)
    except (OSError, UnreadablePdfError):
        print("RESULT: not readable")
        return 2

    result = read_statement(document, ReaderOptions(args.date_format, args.currency))
    by_type = {kind: 0 for kind in TransactionType}
    purchases_sum = 0
    for transaction in result.transactions:
        by_type[transaction.type] += 1
        if transaction.type is TransactionType.PURCHASE:
            purchases_sum += transaction.amount_minor

    expected = result.totals.purchases_minor
    matches = "not found" if expected is None else _yes_no(purchases_sum == expected)
    passed = bool(result.transactions) and matches != "no"

    print(f"pages: {len(document.pages)}")
    print(f"transactions: {len(result.transactions)}")
    print(f"purchases: {by_type[TransactionType.PURCHASE]}")
    print(f"refunds: {by_type[TransactionType.REFUND]}")
    print(f"repayments: {by_type[TransactionType.REPAYMENT]}")
    print(f"unreadable: {len(result.unreadable)}")
    print(f"period found: {_yes_no(result.period is not None)}")
    print(f"balance column found: {_yes_no(result.interpretation.balance_column_found)}")
    print(f"purchases total found: {_yes_no(expected is not None)}")
    print(f"purchases total matches: {matches}")
    print(f"RESULT: {'pass' if passed else 'fail'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
