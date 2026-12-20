# ADR-008: Generic statement reader design

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

Feature 2 is the riskiest part of the product: a rule-based reader for any text-based credit card statement, with no bank-specific code, handling one or two dates, card digits, foreign-currency amounts, running balances, four credit notations, missing years, a column-check override remembered per layout, and a totals check. The PRD gives exact rules and three layouts. The PDF library is named (pdfplumber); the internal design is not.

## Decision

Two stages with a plain-data boundary:

1. **Extraction** (`spend_tracker.pdf.extractor.PdfplumberExtractor`, implementing `services.ports.PdfExtractor`): bytes to `ExtractedDocument(pages=[ExtractedPage(number, lines: list[str], tables: list[list[list[str]]])])`, using `page.extract_text_lines()` (layout-preserving) and `page.extract_tables()`. Raises `UnreadablePdfError` for encrypted, broken or image-only PDFs. Nothing else touches pdfplumber.
2. **Interpretation** (`spend_tracker.domain.statement_reader`, pure): `read_statement(doc, ReaderOptions(date_format, currency, layout_override)) -> StatementReadResult` with `transactions` (date, alternate_date, description, amount, type), `unreadable` lines (page number, raw text), `period`, `totals` (purchases / credits if found), `interpretation` (date column used, balance column found, credit notation seen) and `layout_signature` (normalised header-row text; `None` if no header row is found).

Internal modules, each a small, separately tested step: `tokens.py` (date and amount token regexes), `dates.py` (numeric with `/ - .`, 2/4-digit years, text months, ISO; order from the user's date format; missing year from the statement period, with December/January roll-over), `amounts.py` (credit notations `CR`, leading/trailing minus, parentheses; currency codes and symbols; foreign-amount removal using `domain/currencies.py`, where `$` is never foreign), `lines.py` (line classification: starts with 1 or 2 dates and has at least one money amount; drop a 4-digit card fragment after the dates; two remaining amounts means the last is the balance unless the override says there is no balance column), `classify.py` (credit with `PAYMENT` = repayment, else refund), `period.py` and `totals.py` (statement period and purchase/credit totals by keyword patterns such as "period", "to", "purchases", "credits"), `layout.py` (header signature).

Rules applied in order per line: dates, card digits, foreign amounts, balance, credit notation, description. A matching `statement_layout` row (Feature 2 correction) supplies `layout_override` and wins over the defaults (intake ambiguity 3). Table output from pdfplumber is used only to find the header row; transactions are read from text lines so all layouts go through one path.

No bank names, no per-bank branches, no AI. Fixtures are synthetic (ADR-003). The import service (`services/imports.py`) runs the reader per file, applies merchant names, aliases, rules and duplicate counting, and stores the preview in `pending_import`.

## Consequences

- The PRD's examples for Layouts A, B, C, foreign currency and date order become fast unit tests of `read_statement` on hand-written `ExtractedDocument`s, plus acceptance tests on generated PDFs through the real extractor.
- Unusual layouts degrade into "couldn't read" lines and the totals warning instead of silent errors.
- Multi-line descriptions are out of scope for now (each transaction must be on one line); a continuation-line rule can be added later inside `lines.py`.

## Alternatives Considered

- **Table-first extraction:** pdfplumber's table detection is unreliable on statements without ruling lines; rejected as the primary path.
- **Per-layout parsers (A, B, C):** turns into per-bank code. Rejected; one rule set with options.
- **camelot / tabula / PyMuPDF:** not named in the PRD and add Java or licence (AGPL) issues. Rejected.
- **ML or LLM extraction:** excluded by the PRD.
