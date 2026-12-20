# Build Record — T004: Generic statement reader

Task: T004
Run: RUN-2026-12-20-T004-BUILD
Date: 2026-12-20

## Summary

Implemented the plan's slices 1 to 8. The rule-based reader is pure domain code in
`domain/statement_reader/` (`read_statement` over an `ExtractedDocument`); the `PdfExtractor` port,
the pdfplumber adapter, the shared `FakePdfExtractor` and the `create_app(..., pdf_extractor=...)`
wiring are in place; `scripts/reader_report.py` and `scripts/make_sample_statements.py` exist. No
page, route or database change. No new dependency. The three PDF-free PRD acceptance tests that
belong to later tasks stay skipped.

Notes:
- Encrypted-PDF testing was not added (it would need a new dependency); the generic failure path is
  covered by the garbage-bytes, empty and truncated-PDF tests, as the carry-forward asked.
- Local reference statement run: **not run**. The file is outside the project and the sandbox does
  not allow reading or naming paths outside it, so nothing was read and nothing is named anywhere.
  A person with access can run `uv run python scripts/reader_report.py <path>` locally; it prints
  counts and pass/fail only.
- Assumption: a whole number printed with a foreign symbol or code is kept as a money token (so it
  is dropped as foreign and not left in the description). A code followed directly by a number is a
  prefix, not the previous amount's suffix; `10.00 USD 15.40 AUD` is therefore not supported.
- No CI change.

## Files Changed

Created (src): `domain/transaction_type.py`, `domain/statement_reader/{__init__,models,tokens,dates,amounts,lines,classify,period,totals,layout,reader}.py`, `pdf/extractor.py`.
Changed (src): `domain/errors.py` (`UnreadablePdfError`), `domain/thresholds.py`, `services/ports.py` (`PdfExtractor`), `app.py` (`pdf_extractor`).
Scripts: `scripts/reader_report.py`, `scripts/make_sample_statements.py`.
Tests: `tests/fakes/pdf.py`, `tests/support/documents.py`, `tests/conftest.py` (`fake_pdf`, `app_factory(pdf_extractor=...)`), `tests/unit/{test_read_statement,test_reader_dates,test_reader_amounts,test_reader_lines,test_reader_period_totals,test_fake_pdf,test_reader_report}.py`, `tests/integration/{test_pdfplumber_extractor,test_pdf_wiring}.py`.
Also: `factory/decisions.md` (three Build decisions).

## Validation Evidence

- `factory/validate all`: PASS (5/5). Earlier rounds failed on ruff, ruff format and mypy findings in this task's new files; fixed in 2 rounds.
  - lint: ruff, format, `lint-imports` (4 contracts kept, 0 broken), bandit, repository hygiene clean.
  - typecheck: mypy strict, no issues in 101 source files.
  - build: assets built.
  - test: 357 passed, 77 skipped (pending acceptance tests of later tasks).
  - screens: 2 passed, 17 skipped (pending designed screens).

## Acceptance Tests Enabled

None. The task lists "None"; `tests/acceptance/test_f02_*.py` are untouched and stay skipped.
Every PRD Feature 2 example is covered by the unit tests in `tests/unit/test_read_statement.py`
and, through real PDFs, `tests/integration/test_pdfplumber_extractor.py`.

## Standards Additions

- Scripts in `scripts/` that import `tests.support` put the project root on `sys.path` first
  (`make_sample_statements.py`).
- Reader constants in `domain/thresholds.py`: `PDF_PAGE_CAP`, `CARD_DIGITS_LENGTH`,
  `REPAYMENT_KEYWORD`, `MIN_HEADER_WORDS`.
