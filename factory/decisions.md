# Decisions

## Decomposition (RUN-2026-12-20-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-20-PROJECT-DECOMP): Milestones M1 to M3 follow the PRD's Delivery Milestones unchanged; only M1 is broken into tasks (T001 to T014) — later milestones are planned when the earlier one finishes. Review flags, budgets and recommendations are left out of M1 pages, with template hooks, as intake ambiguity 1 reads.
- Decomposition (RUN-2026-12-20-PROJECT-DECOMP): Acceptance tests drive the app through one shared driver, tests/support/site.py (class Site over TestClient), with seed data through tests/support/builders.py (real imports of generated Layout C PDFs) — keeps URL and form details in one place so frozen tests need no edits when pages are built. Driver methods that need unbuilt pages are stubs raising NotImplementedError, each implemented by the task named in its docstring. Fixtures site and builders replace the logged_in_client name in the testing standard.
- Decomposition (RUN-2026-12-20-PROJECT-DECOMP): Acceptance tests that need several features are assigned to the last task they need (for example AT-019 Layout A and AT-003 GBP go to the dashboard task T010, AT-016 reset-password to T006). Registry has one entry per test function, several per file, one module per feature as ADR-003 says.
- Decomposition (RUN-2026-12-20-PROJECT-DECOMP): Test wording differences between PRD and design mockups (new merchant chip, recurring price chip) are matched loosely in AT-054 to AT-060 (lower case, distinctive part). The ranking example in F7 (total 1,764 per year) is tested as sorted order plus total equals sum of listed savings, because other rules can add recommendations to the seeded data; exact arithmetic belongs in unit tests. The PRD's JOES BARBERS rule in the delete-import test is taught from a Layout A merchant so the rule outlives its transactions.
- Decomposition (RUN-2026-12-20-PROJECT-DECOMP): F10 release workflow is checked by plain text assertions on .github/workflows/release.yml (no YAML dependency exists); the upgrade example is tested as a restart on the same data directory, and the Docker upgrade itself is left to the maintainer. F9 tests use tests/support/docker.py and are auto-skipped by conftest unless SPEND_TRACKER_DOCKER_TESTS=1.

## T001 Plan (RUN-2026-12-20-T001-PLAN)

- T001 (RUN-2026-12-20-T001-PLAN): CSRF cookie is set on a GET only when the page renders a token; 'a GET sets no state' means no database or server-side state — a double-submit token needs a cookie
- T001 (RUN-2026-12-20-T001-PLAN): CSRF is a pure ASGI middleware that buffers and replays the body, accepting csrf_token form field or X-CSRF-Token header — no per-route code and the body still reaches the route
- T001 (RUN-2026-12-20-T001-PLAN): web/ types its session via services/session.py re-exporting Session; web import-linter contract may need allow_indirect_imports=true (direct db/sqlalchemy imports stay forbidden) — otherwise web cannot call any service
- T001 (RUN-2026-12-20-T001-PLAN): Setup gate caches 'account exists' on app.state once true — the account is never deleted, so steady state costs no query
- T001 (RUN-2026-12-20-T001-PLAN): Money stays integer hundredths for every currency; JPY and KRW round half away from zero to whole units when formatted — matches the PRD example 1,234.56 shown as 1,235 yen
- T001 (RUN-2026-12-20-T001-PLAN): Currency symbols: dollar sign for AUD/USD/NZD/CAD, S$ HK$ NT$ MX$ R$ for others, letter symbols (CHF kr R RM Rp zl Kc Ft AED) get a space before the amount — PRD only fixes AUD, EUR, JPY examples
- T001 (RUN-2026-12-20-T001-PLAN): date_format_set_by_user is true when the posted flag is true or the format differs from the currency default — the no-JS case still records a deliberate choice
- T001 (RUN-2026-12-20-T001-PLAN): Setup validation errors are collected per field with status 400 and passwords never echoed; extra messages: Username is required, Username must be 64 characters or fewer, Choose a currency, Choose a date format — PRD is silent
- T001 (RUN-2026-12-20-T001-PLAN): category table has unique lower-cased name_key; default categories inserted by the account service from domain/categories.py with stable keys — per ADR-004
- T001 (RUN-2026-12-20-T001-PLAN): Secret key loader lives in config.py and is called from create_app; Existing skeleton tests loading / create an account first rather than exempting / from the gate; successful setup redirects 303 to /login which T002 delivers

## T001 Build (RUN-2026-12-20-T001-BUILD)

- T001 (RUN-2026-12-20-T001-BUILD): Set allow_indirect_imports = true on the web import-linter contract — web reaches db and sqlalchemy only through services (ADR-002); direct imports stay forbidden, as the Plan's carry-forward anticipated.
- T001 (RUN-2026-12-20-T001-BUILD): The browser frame test registers its console listeners after account creation — account creation ends on /login, a 404 until T002, which Chromium logs as a console error; the dashboard assertions are unchanged.

## T001 QA (RUN-2026-12-20-T001-QA)

- T001 (RUN-2026-12-20-T001-QA): web import-linter contract uses allow_indirect_imports = true: accepted as non-blocking spec question — plan decision 3 and Approach item 6 authorise it; direct web imports of db, pdf and sqlalchemy stay forbidden and lint-imports reports 4 contracts kept

## T004 Plan (RUN-2026-12-20-T004-PLAN)

- T004 (RUN-2026-12-20-T004-PLAN): Extraction dataclasses (ExtractedDocument, ExtractedPage) live in domain/statement_reader/models.py and services/ports.py imports them — layer order (services > pdf > domain) leaves no other legal home
- T004 (RUN-2026-12-20-T004-PLAN): PdfExtractor.extract(file_name, content) takes the file name — the shared fake keys results by name and records calls
- T004 (RUN-2026-12-20-T004-PLAN): UnreadablePdfError is a SpendTrackerError in domain/errors.py with message Couldn't read any transactions from this PDF — the import service can show it directly
- T004 (RUN-2026-12-20-T004-PLAN): A PDF over 200 pages is refused with UnreadablePdfError rather than truncated — nothing is silently skipped
- T004 (RUN-2026-12-20-T004-PLAN): If the user's numeric date order gives an impossible date, the other order is tried before the line is unreadable — avoids losing lines that are unambiguous
- T004 (RUN-2026-12-20-T004-PLAN): Text-month dates with a printed year need a 1900-2099 year; a missing year uses the statement period; with no period the line is unreadable — card digits are never read as a year and no year is guessed
- T004 (RUN-2026-12-20-T004-PLAN): Description is the text before the first money token, so a leading foreign amount like USD 10.00 is excluded — keeps merchant text clean for later categorisation
- T004 (RUN-2026-12-20-T004-PLAN): Whole-number amounts count only for zero-decimal currencies and only in the trailing run of money tokens — store numbers in descriptions are never amounts
- T004 (RUN-2026-12-20-T004-PLAN): With 3+ amounts the first is the transaction and the last the balance; with no-balance override and 2+ amounts the line is unreadable — ambiguous lines are surfaced rather than guessed
- T004 (RUN-2026-12-20-T004-PLAN): balance_column_found is true when more than half of parsed lines had two or more amounts — simple majority rule, PRD silent
- T004 (RUN-2026-12-20-T004-PLAN): Foreign detection uses the 30 supported ISO codes plus a short list of common others; single-letter symbols such as R are never used — avoids false positives in descriptions
- T004 (RUN-2026-12-20-T004-PLAN): reader_report.py passes when at least one transaction is read and, if a purchases total is found, extracted purchases equal it; absent total is reported as not found — matches the PRD local-check example without failing statements with no total
- T004 (RUN-2026-12-20-T004-PLAN): make_sample_statements.py takes an explicit output folder and adds the project root to sys.path — scripts run via uv run python scripts/x.py do not see tests/

## T004 Build (RUN-2026-12-20-T004-BUILD)

- T004 (RUN-2026-12-20-T004-BUILD): A whole number printed with a foreign symbol or code is kept as a money token so it is dropped as foreign and stays out of the description — otherwise a yen amount on an AUD statement would leak into the description
- T004 (RUN-2026-12-20-T004-BUILD): A trailing currency code is read as a suffix only when no number follows it, so 10.00 AUD 15.40 does not swallow the next amount's code — the ambiguous case 10.00 USD 15.40 AUD is not supported and is left to the unreadable list
- T004 (RUN-2026-12-20-T004-BUILD): The local reference statement run is recorded as not run — the file lies outside the project and the sandbox forbids naming or reading paths outside it, so nothing was read or named

## T004 QA (RUN-2026-12-20-T004-QA)

- T004 (RUN-2026-12-20-T004-QA): Keep the plan's rules for first own-currency amount as the transaction amount and PAYMENT as a case-insensitive substring for repayments; not sent back to Build — both are written in the plan's reader rules, so the findings are spec questions, and T007's per-file layout overrides and the user's own category edits are the corrections for real statements.
