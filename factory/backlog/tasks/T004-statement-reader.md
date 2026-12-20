# T004 — Generic statement reader
Epic: E2
Milestone: M1
Depends on: T001
Size: L
Priority: 15
Acceptance tests: None

## Summary

A rule-based reader that turns any text-based credit card statement PDF into transactions, with no bank-specific code. It is the riskiest part of the product, so it is built and proven on its own before any page uses it. Its behaviour is checked by unit tests on all three layouts, by the real extractor on the generated PDFs, and by a local-only report against the maintainer's reference statement.

## Scope

In scope (ADR-008, ADR-002):
- **Port and adapter**: `PdfExtractor` protocol in `services/ports.py` and `pdf/extractor.py:PdfplumberExtractor` returning `ExtractedDocument(pages=[ExtractedPage(number, lines, tables)])` from bytes using `extract_text_lines()` and `extract_tables()`; `UnreadablePdfError` for encrypted, broken and image-only PDFs; a page cap (200). Nothing else imports pdfplumber.
- **Shared fake**: `tests/fakes/pdf.py:FakePdfExtractor` (`pages`, `pages_by_name`, `fail_with`, `calls`), a `fake_pdf` fixture, and `create_app(..., pdf_extractor=...)` plus `app_factory(pdf_extractor=...)`.
- **Interpretation** in `domain/statement_reader/` (pure), with `read_statement(doc, ReaderOptions(date_format, currency, layout_override)) -> StatementReadResult` (transactions with date, alternate date, description, amount in minor units, type; unreadable lines with page number; statement period; purchase and credit totals when found; the interpretation (date column used, balance column found, credit notation seen); the layout signature, or None when no header row is found). Modules as in ADR-008: tokens, dates, amounts, lines, classify, period, totals, layout.
- **Rules from the PRD**: a line is a transaction when it starts with one or two dates and has at least one amount; numeric dates with `/`, `-`, `.` and 2- or 4-digit years, in the order of the user's date format; text-month dates (`03 Apr 2026`, `Apr 03 2026`, `03 Apr`, `Apr 03`) with a missing year taken from the statement period, including a December to January roll-over; `YYYY-MM-DD`; two dates means the earlier one; foreign-currency amounts ignored (ISO code before or after, or a symbol belonging only to another currency; `$` is never foreign; an amount marked with the user's own currency counts), using `domain/currencies.py` from T001; with two amounts left the last is the running balance; credits marked `CR`, leading minus, trailing minus or parentheses; a short number after the dates that looks like card digits is dropped; the description is the remaining text as printed; a credit with `PAYMENT` in the description is a repayment, any other credit a refund.
- **Reports**: `scripts/reader_report.py <path>` prints only counts and pass or fail, never statement content, for the maintainer's local reference statement. `scripts/make_sample_statements.py` writes the three synthetic layouts (from `tests/support/statements.py`) to a folder for manual trials and the README.
- The local reference statement is read in place, if the sandbox allows, with `uv run python scripts/reader_report.py <path>`. It is never copied into the project, named or quoted in any committed file. If it cannot be read the result is "not run" and is reported at the checkpoint.

Out of scope: upload, preview and saving (T005), the column override and totals warning pages (T007), merchant names and categories (T009).

## Acceptance Criteria

- [ ] Unit tests on `read_statement` cover every PRD Feature 2 example: Layout A (7 rows, dates, October supermarket), Layout B with period, Layout C, the foreign-currency line, `03/04/2026` for MM/DD and DD/MM users, plus: 2-digit years, `/ - .` separators, `YYYY-MM-DD`, text-month dates with and without a year, a statement spanning a year end, all four credit notations, card-digit dropping, a `$` amount for an AUD user and a `€` or `£` amount (ignored), `AUD 15.40` for an AUD user (kept), zero-decimal currencies, a line with one amount in a statement with and without a balance column, and lines that are ignored (headers, notices, footers).
- [ ] The real `PdfplumberExtractor` reads PDFs from `tests/support/statements.py` (layouts A, B, C, no-transactions, image-only) in an integration test and the reader returns the expected transactions end to end; the image-only PDF raises `UnreadablePdfError`.
- [ ] `FakePdfExtractor` and its fixtures exist and are used by at least one test.
- [ ] No bank or issuer name, local path or personal data appears in code, tests or output (`lint` repository hygiene stays clean).
- [ ] `scripts/reader_report.py` exists and has a test using a synthetic PDF; the result of running it on the local reference statement is reported (pass or fail and counts only, or "not run").
- [ ] The domain layer imports no `pdfplumber`, `sqlalchemy` or web code (`lint-imports` passes).
- [ ] `factory/validate all` passes.

## Notes

- Multi-line descriptions are out of scope (ADR-008): each transaction must be on one line.
- `tests/unit/test_statement_fixtures.py` already proves the generated PDFs round-trip through pdfplumber as single text lines.
- Thresholds and keyword lists (`PAYMENT`, card-digit length, balance rule) are constants in `domain/thresholds.py` or the reader's own constants module.
