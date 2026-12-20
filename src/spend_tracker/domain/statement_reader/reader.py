"""``read_statement``: extracted text lines in, transactions and what was understood out."""

from spend_tracker.domain.currencies import DATE_FORMATS, get_currency
from spend_tracker.domain.statement_reader.layout import layout_signature
from spend_tracker.domain.statement_reader.lines import ParsedLine, collapse, parse_line
from spend_tracker.domain.statement_reader.models import (
    CreditNotation,
    DateChoice,
    ExtractedDocument,
    Interpretation,
    ReaderOptions,
    StatementReadResult,
    UnreadableLine,
)
from spend_tracker.domain.statement_reader.period import find_period, starts_with_date
from spend_tracker.domain.statement_reader.totals import find_totals


def read_statement(document: ExtractedDocument, options: ReaderOptions) -> StatementReadResult:
    if options.date_format not in DATE_FORMATS:
        raise ValueError(f"Unknown date format: {options.date_format}")
    get_currency(options.currency)  # a KeyError for an unknown currency

    pages = [(page.number, [collapse(line) for line in page.lines]) for page in document.pages]
    all_lines = [line for _, lines in pages for line in lines if line]
    period = find_period(all_lines, options.date_format)
    totals = find_totals(all_lines, options.date_format, options.currency)
    signature = layout_signature(document, options.date_format)

    override = options.layout_override
    choice = (override.date_choice if override else None) or DateChoice.EARLIER

    parsed: list[ParsedLine] = []
    unreadable: list[UnreadableLine] = []
    for number, lines in pages:
        for line in lines:
            if not line or not starts_with_date(line, options.date_format):
                continue
            result = parse_line(line, options, period, choice)
            if result is None:
                unreadable.append(UnreadableLine(number, line))
            else:
                parsed.append(result)

    with_balance = sum(1 for p in parsed if p.amount_count >= 2)
    balance_found = with_balance * 2 > len(parsed)
    if override is not None and override.has_balance_column is not None:
        balance_found = override.has_balance_column
    seen = {notation for p in parsed for notation in p.notations}
    interpretation = Interpretation(
        date_column=choice,
        two_dates_seen=any(p.two_dates for p in parsed),
        balance_column_found=balance_found,
        credit_notations=tuple(n for n in CreditNotation if n in seen),
    )
    return StatementReadResult(
        transactions=[p.transaction for p in parsed],
        unreadable=unreadable,
        period=period,
        totals=totals,
        interpretation=interpretation,
        layout_signature=signature,
    )
