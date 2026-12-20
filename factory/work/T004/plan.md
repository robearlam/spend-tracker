# Task Plan — T004: Generic statement reader

Task: T004
Run: RUN-2026-12-20-T004-PLAN
Date: 2026-12-20

## Goal

Build the rule-based statement reader of PRD Feature 2 and prove it on its own, before any page uses it. Two pure-data stages: a pdfplumber adapter turns PDF bytes into text lines and tables (`PdfExtractor` port), and a pure domain function `read_statement` turns those lines into transactions, unreadable lines, statement period, totals, the interpretation and a layout signature. No page, route or database change: upload, preview and saving are T005.

## Acceptance Criteria

PRD acceptance tests turned on: none (the task lists "None"). The `tests/acceptance/test_f02_*.py` tests stay `skip`ped; T005 and later tasks turn them on. Build must not edit them. The reader must nevertheless produce what those tests will later expect (the PRD examples below).

1. `read_statement` unit tests (hand-written `ExtractedDocument`s) cover every PRD Feature 2 example:
   - Layout A (user AUD, `DD/MM/YYYY`): 7 transactions; purchases 2.00, 55.35, 13.00, 38.00, 84.25 dated 2026-11-01 (x4) and 2026-10-31; refund 15.00 on 2026-11-04; repayment 1,000.00 on 2026-11-10; both `PROVIDORE` rows kept; balance column found; credit notation `CR`; the later date of each pair is in `alternate_date`.
   - Layout B with period `01 Nov 2026 to 30 Nov 2026`: 2026-11-01 5.50, 2026-11-02 72.10 purchases, 2026-11-03 refund 20.00, 2026-11-05 repayment 500.00; no balance column.
   - Layout C: 2026-11-01 purchase 16.99, 2026-11-04 refund 42.00 (parentheses); no period.
   - Foreign line `06/11/2026  04/11/2026  0000  EXAMPLE APP STORE USD 10.00   $15.40   $1,207.25`: one purchase of 1540 on 2026-11-04; `$1,207.25` is the balance.
   - `03/04/2026  EXAMPLE CAFE  5.50`: 2026-03-04 for `MM/DD/YYYY`, 2026-04-03 for `DD/MM/YYYY`.
2. Further unit tests: 2-digit years (`03-04-26`); `/`, `-`, `.` separators; `YYYY-MM-DD`; text-month dates `03 Apr 2026`, `Apr 03 2026`, `03 Apr`, `Apr 03` with and without a year; a statement spanning a year end (period 15 Dec 2026 to 14 Jan 2027: `28 Dec` is 2026, `03 Jan` is 2027); all four credit notations (`CR`, leading minus on `-$15.00` and `-15.00`, trailing minus `15.00-`, parentheses `($15.00)`); card digits dropped (and a 4-digit number that is the only thing left after the dates is not dropped); `$` kept for an AUD user; `€` and `£` amounts ignored for an AUD user; `AUD 15.40` kept for an AUD user; `10.00 EUR` ignored; `USD 10.00` kept for a USD user; zero-decimal currencies (`¥1,235` and `1,235` for a JPY user give 123500 minor units; `¥` is ignored for an AUD user); a line with one amount in a statement with a balance column and in one without; `layout_override` (later date column; "no balance column"); lines that are ignored (headers, notices, footers, summary lines, a title line); lines that start with a date but cannot be read go to `unreadable` with the page number (no amount, impossible date such as 31/02, text-month date with no year and no period).
3. Reader output also tested for: statement period (`Statement period  01 Nov 2026 to 30 Nov 2026`, numeric dates in the user's format, none found gives `None`); totals (`Total purchases    $1,195.20` gives purchases 119520; a credits total; none gives `None`); layout signature (normalised header row text such as `processed transaction card description amount balance`; `None` with no header row; header found from a table row when no text line qualifies).
4. The real `PdfplumberExtractor` reads PDFs from `tests/support/statements.py` (layouts A, B, C, no-transactions) in an integration test and `read_statement` returns the expected transactions end to end. `image_only` raises `UnreadablePdfError`, as do non-PDF bytes, a truncated PDF and a PDF over the page cap (200). The no-transactions PDF extracts fine and reads as zero transactions with no unreadable lines.
5. `FakePdfExtractor` (`pages`, `pages_by_name`, `fail_with`, `calls`), the `fake_pdf` fixture, `create_app(..., pdf_extractor=...)` and `app_factory(pdf_extractor=...)` exist; at least one test uses them (the app holds the fake in `app.state.pdf_extractor`; the fake's own behaviours are unit tested).
6. `UnreadablePdfError` is a `SpendTrackerError` whose `message` is `Couldn't read any transactions from this PDF`.
7. No bank or issuer name, local path or personal data in code, tests or script output; `factory/validate lint` (repository hygiene) stays clean. Fixtures are the existing synthetic ones.
8. `scripts/reader_report.py <path>` prints only counts and pass/fail; a test runs it on a synthetic PDF and checks the output holds no description text. `scripts/make_sample_statements.py <folder>` writes the three synthetic layouts. The result of running the report on the local reference statement (the "Development reference" in PRD Feature 2) is recorded in the build report as pass/fail and counts only, or "not run" if the sandbox cannot read it. The file is never copied, named or quoted.
9. The domain layer imports no `pdfplumber`, `sqlalchemy` or web code; `pdf/` is the only importer of pdfplumber (`lint-imports` passes).
10. `factory/validate all` passes.

## Design

Stack design kinds in play: data shapes (no database), plus a CLI-like developer script surface. No UI, routes or migrations.

### Types (all `@dataclass(frozen=True, slots=True)`, in `domain/statement_reader/models.py`)

The extraction types live in the domain (not in `services/ports.py`) because `pdf/` may not import `services/` and `domain/` may not import either; `services/ports.py` imports them for the protocol.

- `ExtractedPage(number: int, lines: list[str], tables: list[list[list[str]]] = [])` (use `field(default_factory=list)`); `ExtractedDocument(pages: list[ExtractedPage])`.
- `DateChoice(StrEnum)`: `EARLIER`, `LATER` (which of two dates is the transaction date; default `EARLIER`).
- `CreditNotation(StrEnum)`: `CR`, `LEADING_MINUS`, `TRAILING_MINUS`, `PARENTHESES`.
- `LayoutOverride(date_choice: DateChoice | None = None, has_balance_column: bool | None = None)` (T007 will fill it from a stored `statement_layout`).
- `ReaderOptions(date_format: str, currency: str, layout_override: LayoutOverride | None = None)`; `date_format` is one of `DATE_FORMATS`, `currency` a code from `domain/currencies.py`.
- `ReadTransaction(date, alternate_date: date | None, description: str, amount_minor: int, type: TransactionType)`. `amount_minor` is a positive magnitude; the sign lives in the type.
- `UnreadableLine(page_number: int, text: str)`; `StatementPeriod(start: date, end: date)`; `StatementTotals(purchases_minor: int | None, credits_minor: int | None)`.
- `Interpretation(date_column: DateChoice, two_dates_seen: bool, balance_column_found: bool, credit_notations: tuple[CreditNotation, ...])`.
- `StatementReadResult(transactions, unreadable, period: StatementPeriod | None, totals: StatementTotals, interpretation, layout_signature: str | None)`.
- `domain/transaction_type.py`: `TransactionType(StrEnum)` with `PURCHASE="purchase"`, `REFUND="refund"`, `REPAYMENT="repayment"` (T005 and the ORM reuse it).
- `domain/errors.py`: `UnreadablePdfError(SpendTrackerError)`, message `Couldn't read any transactions from this PDF`.
- `domain/thresholds.py` (PRD wording in comments): `PDF_PAGE_CAP = 200`, `CARD_DIGITS_LENGTH = 4`, `REPAYMENT_KEYWORD = "PAYMENT"`, `MIN_HEADER_WORDS = 2`.

### Port and adapter

- `services/ports.py`: `class PdfExtractor(Protocol): def extract(self, file_name: str, content: bytes) -> ExtractedDocument: ...` (the file name lets the fake key results by name and record calls).
- `pdf/extractor.py`: `PdfplumberExtractor` implementing it (see Approach).

### Reader rules (domain/statement_reader/)

Per line, in the ADR-008 order: dates, card digits, foreign amounts, balance, credit notation, description. Whitespace runs are collapsed to one space first (the description is "as printed" apart from that).

- **Leading dates** (`dates.py`): up to two dates at the start of the line. Accepted forms: `YYYY-MM-DD`; numeric `d/m/y` with `/`, `-` or `.` (same separator throughout) and 2- or 4-digit years (2-digit means 2000 + yy); text-month `DD Mon YYYY`, `Mon DD YYYY`, `DD Mon`, `Mon DD` (English month names and 3-letter abbreviations, `Sept` too, case-insensitive). A year after a text month must look like a year (1900 to 2099) so card digits are not swallowed. Numeric order follows the user's format: `MM/DD/YYYY` is month-first, `DD/MM/YYYY` and `YYYY-MM-DD` are day-first; if the preferred order is impossible (month over 12) the other order is tried; if both fail the line is unreadable. A missing year is resolved against the statement period: among the years start-1, start, end, end+1 choose the valid date inside the period, else the nearest to it (so 28 Dec resolves into a 15 Dec to 14 Jan period, and 31 Oct into a November statement). No period and no year makes the line unreadable.
- **Two dates**: the transaction date is the earlier (`DateChoice.EARLIER`), the other goes to `alternate_date`; `layout_override.date_choice = LATER` swaps them. One date: `alternate_date=None`, and the choice has no effect.
- **Card digits** (`lines.py`): right after the dates, a token of exactly `CARD_DIGITS_LENGTH` digits (optionally masked with leading `x`/`*`) is dropped if more text follows it.
- **Money tokens** (`amounts.py`, `tokens.py`): number with English separators (`1,234.56`) and one or two decimals; optional currency symbol or ISO code before or after (`$`, `USD 10.00`, `10.00 EUR`, `AUD 15.40`); optional sign or parentheses and `CR` suffix attached to the token. Whole-number tokens (no decimals) count only for a zero-decimal user currency (JPY, KRW) and only in the trailing run of money tokens at the end of the line. Values become `amount_minor` as hundredths of the printed unit (so `¥1,235` is 123500, matching `format_money`). Percentages are not amounts. English number formats only.
- **Foreign amounts**: an amount is foreign, and dropped, when its ISO code is a known code other than the user's currency (the 30 supported codes plus a short list of other common codes, in `tokens.py`), or its symbol belongs only to other currencies (via `domain/currencies.py`; longest symbol first, so `S$`, `HK$`, `MX$`, `NT$`, `R$` are foreign for an AUD user). A bare `$` is never foreign. An amount carrying the user's own symbol or code is kept. Single-letter symbols (`R`) are not used for foreign detection (they appear in ordinary descriptions).
- **Balance**: after removing foreign amounts, one amount is the transaction amount; two, the last is the running balance and is ignored; three or more, the first is the amount and the last the balance (the rest ignored). `layout_override.has_balance_column = False` keeps no balance: a one-amount line is unchanged and a line with two or more amounts becomes unreadable (ambiguous). `balance_column_found` is true when more than half of the parsed lines had two or more amounts.
- **Credit notation**: `CR` suffix, leading minus (`-$15.00`, `-15.00`, `$-15.00`, real minus sign), trailing minus (`15.00-`), parentheses. Anything else is a purchase. Notation applies to the transaction amount only (the balance's `CR`/`DR` is ignored). A minus counts only when attached to the number or symbol with no space, so `PAYMENT - THANK YOU` is not a credit marker. `credit_notations` lists those seen.
- **Description**: the text between the dates (and dropped card digits) and the first money token, foreign tokens included as money tokens (so a leading `USD 10.00` is not in the description). An empty description makes the line unreadable.
- **Type** (`classify.py`): credit with `PAYMENT` (case-insensitive substring) in the description is `REPAYMENT`, any other credit `REFUND`, non-credit `PURCHASE`.
- **Period** (`period.py`): on lines that do not start with a date, two dates joined by `to`, `until`, `through` or a dash, either text-month or numeric in the user's order, both with years. Start is the earlier. The first match in the document wins. Period is found in a first pass over all pages so a year-less line on page 2 can use a period on page 1.
- **Totals** (`totals.py`): on lines that do not start with a date, an amount (last money token on the line) on the first line matching `total purchases|debits`, else `purchases|debits`; credits likewise with `total credits|refunds`, else `credits`. Absent gives `None`. Comparing totals with extracted sums and the warning wording are T007.
- **Layout signature** (`layout.py`): the last non-transaction line before the first transaction line that has at least `MIN_HEADER_WORDS` words from a header vocabulary (`date`, `processed`, `posted`, `transaction`, `description`, `details`, `card`, `reference`, `amount`, `debit`, `credit`, `balance`), lowercased with whitespace collapsed; else the first table row meeting the same test, cells joined by a space; else `None`.
- **Unreadable**: a line that starts with a date but yields no transaction (no amount, impossible date, missing year, ambiguous amounts, empty description) goes to `unreadable` with its page number. Lines that do not start with a date are ignored silently.

### CLI/script surface

- `uv run python scripts/reader_report.py <path> [--currency AUD] [--date-format DD/MM/YYYY]`. Prints only: `pages`, `transactions`, `purchases`, `refunds`, `repayments`, `unreadable`, `period found`, `balance column found`, `purchases total found`, `purchases total matches`, then `RESULT: pass` or `RESULT: fail`. Pass means at least one transaction, and when a purchases total was found the extracted purchases sum equals it. Exit 0 on pass, 1 on fail, 2 for usage error or an unreadable PDF (prints `RESULT: not readable`, never the path or message). No description, amount, date, file name or path is ever printed.
- `uv run python scripts/make_sample_statements.py <folder>`: creates the folder and writes `sample-layout-a.pdf`, `sample-layout-b.pdf`, `sample-layout-c.pdf` using `tests/support/statements.py`; prints the file names it wrote. The script puts the project root on `sys.path` first so `tests` imports when run as `uv run python scripts/...`.

## Approach

Follow ADR-008 exactly: extraction and interpretation are separate, joined by plain data, so the PRD examples become fast unit tests on hand-written `ExtractedDocument`s and the real extractor is tested separately on generated PDFs.

- `PdfplumberExtractor.extract`: open with `pdfplumber.open(io.BytesIO(content))`; if the page count exceeds `PDF_PAGE_CAP` raise `UnreadablePdfError` before extracting; for each page take `[line["text"] for line in page.extract_text_lines()]` (blank lines dropped) and `extract_tables()` with `None` cells turned into `""` (a table failure on a page yields no tables, not an error); if no page has any line, raise `UnreadablePdfError` (image-only). The adapter is the one allowed place that catches `Exception` (library failures, encryption, broken files) and converts it to `UnreadablePdfError`; `UnreadablePdfError` itself passes through. It never logs file content; at most a count.
- Interpretation is built from small pure functions so each rule is table-tested: `tokens.py` (regexes, month names, code list, vocabulary), `dates.py`, `amounts.py`, `lines.py` (one line to one candidate transaction or `None`), `classify.py`, `period.py`, `totals.py`, `layout.py`, and `reader.py` holding `read_statement` and the orchestration (pass one: period, totals, signature; pass two: lines; then the interpretation). `__init__.py` re-exports the public names. Pure `re` and `decimal` from the standard library, no new dependency. Amounts parse with `Decimal` and round half up to hundredths, never float.
- Tables are used only to find a header row, as ADR-008 says; transactions always come from text lines.
- App wiring: `create_app(settings, *, clock, pdf_extractor)` sets `app.state.pdf_extractor = pdf_extractor or PdfplumberExtractor()`; nothing reads it yet (T005 will). `tests/conftest.py` gains `fake_pdf` and `app_factory(..., pdf_extractor=...)`.
- Files created: `src/spend_tracker/domain/transaction_type.py`, `src/spend_tracker/domain/statement_reader/{__init__,models,tokens,dates,amounts,lines,classify,period,totals,layout,reader}.py`, `src/spend_tracker/pdf/extractor.py`, `scripts/reader_report.py`, `scripts/make_sample_statements.py`, `tests/fakes/pdf.py`, `tests/support/documents.py` (builder of `ExtractedDocument` from lines), and the test modules in the Test Plan. Files changed: `domain/errors.py`, `domain/thresholds.py`, `services/ports.py`, `app.py`, `tests/conftest.py`.

## Slices

1. **Foundations**: `TransactionType`, `UnreadablePdfError`, thresholds, `models.py`, `tests/support/documents.py`. Unit test for the error message.
2. **Dates and period**: `tokens.py` (dates part), `dates.py`, `period.py`, with table-driven tests (formats, separators, 2-digit years, text months, order by user format, fallback order, year resolution including the year end).
3. **Amounts**: money token parsing, foreign detection, credit notations, zero-decimal currencies, with table-driven tests.
4. **Line and statement reading**: `lines.py`, `classify.py`, `reader.py`; the balance rule, card digits, description, unreadable lines, interpretation, overrides. Tests for all PRD examples (A, B, C, foreign, date order) and the ignored lines.
5. **Totals and layout signature**: `totals.py`, `layout.py`, wired into `read_statement`, with tests.
6. **Port, adapter, fake, wiring**: `PdfExtractor` protocol, `PdfplumberExtractor`, `FakePdfExtractor`, `fake_pdf` and `app_factory(pdf_extractor=...)`, `create_app(pdf_extractor=...)`. Unit tests of the fake; integration tests of the adapter on generated PDFs plus end-to-end through `read_statement`.
7. **Scripts**: `reader_report.py` and `make_sample_statements.py` with tests; then run the report on the local reference statement as the Build agent's last step and record the result (counts and pass/fail only, or "not run").
8. **Full validation**: `factory/validate all`; fix lint, mypy strict and import-linter findings.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 PRD examples | `tests/unit/test_read_statement.py`: Layout A, B, C, foreign line, date order (parametrised over `MM/DD/YYYY` and `DD/MM/YYYY`), using hand-written documents from `tests/support/documents.py` and the line constants in `tests/support/statements.py`. |
| 2 rules | `tests/unit/test_reader_dates.py` (formats, separators, 2-digit years, text months, year resolution, year end, invalid dates), `tests/unit/test_reader_amounts.py` (notations, foreign symbols and codes, `$`, own code, zero-decimal, percent not an amount), `tests/unit/test_reader_lines.py` (card digits, balance rule with and without a balance column, overrides, unreadable lines, ignored lines). All table-driven with `pytest.mark.parametrize`. |
| 3 period, totals, signature | `tests/unit/test_reader_period_totals.py`, `tests/unit/test_reader_layout.py`. |
| 4 real extractor | `tests/integration/test_pdfplumber_extractor.py`: generated layouts A, B, C and no-transactions give the expected transactions through `read_statement`; image-only, garbage bytes, truncated PDF and a 201-page PDF raise `UnreadablePdfError`; adapter never returns more than the page cap. An encrypted PDF case is added if fpdf2 can produce one without a new dependency; otherwise the generic failure path is covered by the garbage-bytes case. |
| 5 fake and wiring | `tests/unit/test_fake_pdf.py` (pages, `pages_by_name`, `fail_with`, `calls`); `tests/integration/test_pdf_wiring.py` (`app_factory(pdf_extractor=fake_pdf)` puts the fake on `app.state`; the default is `PdfplumberExtractor`). |
| 6 error | `tests/unit/test_errors.py` or the extractor test asserts `UnreadablePdfError().message`. |
| 7 hygiene | `factory/validate lint` (repository hygiene); fixtures only use `EXAMPLE` merchants and card `0000`; the report test asserts no description appears in stdout. |
| 8 scripts | `tests/unit/test_reader_report.py` loads the script by path with `importlib`, runs `main([...])` on a synthetic PDF in `tmp_path` and checks exit code, the counts, and that stdout holds no merchant text, plus the failure exit codes for a missing file and a non-PDF; `tests/unit/test_make_sample_statements.py` checks three PDFs written. Local reference run is a manual step reported in the build report. |
| 9 layers | `factory/validate lint` (`lint-imports`: layers, "Domain is pure"). |
| 10 | `factory/validate all`. |

## Risks

- The reader is the riskiest part: real statements may print amounts or dates in ways the synthetic layouts do not. Mitigation: the local reference run, the unreadable-lines output (nothing is dropped silently), and the totals check in T007.
- Descriptions that contain a decimal-looking number (`2 FOR 1 5.50`) end the description early. Accepted; multi-line and unusual descriptions are out of scope (ADR-008).
- A one-amount dated line that is really a balance line (for example a brought-forward row) is read as a transaction. The totals warning in T007 is the safety net.
- pdfplumber may split a visual line in two on real statements. Out of scope here; the unreadable list will show it.
- `extract_tables()` can be slow on large PDFs. The 200-page cap bounds it, and a table failure never fails the extraction.
- Encrypted-PDF testing may not be possible without a new dependency; handled by the generic failure path and the garbage-bytes test.
- The local reference statement may not be readable from the sandbox; then the result is "not run" and the checkpoint reports it.

## Decisions

Recorded with `factory-state decision add`:

1. Extraction dataclasses live in `domain/statement_reader/models.py`, and `services/ports.py` imports them: the layer order (`services` over `pdf` over `domain`) leaves no other legal home.
2. `PdfExtractor.extract(file_name, content)` takes the file name so the shared fake can key results by name and record calls.
3. `UnreadablePdfError` is a `SpendTrackerError` in `domain/errors.py` with the PRD message, so the import service can show it directly.
4. A PDF over 200 pages is refused with `UnreadablePdfError` rather than truncated, so nothing is silently skipped.
5. When the user's numeric date order gives an impossible date, the other order is tried before the line is called unreadable.
6. Text-month dates need a 4-digit year (1900 to 2099) when a year is printed, so card digits and amounts are never read as a year; a missing year uses the statement period, and with no period the line is unreadable.
7. The description is the text before the first money token, so a leading foreign amount (`USD 10.00`) is excluded from it.
8. Whole-number amounts count only for zero-decimal currencies and only in the trailing run of money tokens, so store numbers in descriptions are never amounts for two-decimal currencies.
9. With three or more amounts the first is the transaction amount and the last the balance; with "no balance column" and two or more amounts the line is unreadable rather than guessed.
10. `balance_column_found` is true when more than half of the parsed lines had two or more amounts.
11. Foreign detection uses the 30 supported codes plus a short list of other common ISO codes; single-letter symbols such as `R` are never used to detect foreign amounts.
12. `reader_report.py` passes when at least one transaction is read and, if a purchases total is found, the extracted purchases equal it; absent total is reported as "not found", not a failure.
13. `make_sample_statements.py` takes an explicit output folder and adds the project root to `sys.path` because scripts run as `uv run python scripts/...` do not see `tests/`.
