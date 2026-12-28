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

## T002 Plan (RUN-2026-12-20-T002-PLAN)

- T002 (RUN-2026-12-20-T002-PLAN): Lockout is installation-wide: every failed attempt counts whatever username was typed, and no username is stored — single-user app, and per-username counting would let invented usernames dodge the limit
- T002 (RUN-2026-12-20-T002-PLAN): Only failures are stored; attempts refused while locked are neither checked nor recorded, and a success does not clear earlier failures; lock runs from the fifth-earliest failure in the window plus 15 minutes — matches the PRD's literal wording and keeps the lock from extending
- T002 (RUN-2026-12-20-T002-PLAN): Logged-in CSRF token is HMAC(app secret, session csrf_secret) and is the only token accepted inside a session; pre-login forms keep the st_csrf double-submit cookie — follows ADR-006 and stops a stale pre-login token working in a session
- T002 (RUN-2026-12-20-T002-PLAN): Auth gate is an app-level dependency with an explicit PUBLIC_PATHS list matched on the route path template, so new routers are protected by default; unmatched URLs stay 404 — fails closed as the task notes require
- T002 (RUN-2026-12-20-T002-PLAN): Both login failures (invalid and locked) return status 400; session cookie has a 30-day Max-Age re-issued when last_seen_at refreshes — coding standard says form errors are 400, and a browser-session cookie would break the 30-day idle rule on browser restart
- T002 (RUN-2026-12-20-T002-PLAN): Session lifecycle goes in new services/sessions.py (with end_all for T003), login and lockout in services/auth.py; timestamps use a UtcDateTime TypeDecorator (naive UTC stored, aware UTC read) — SQLite drops tzinfo and later tasks need a safe type
- T002 (RUN-2026-12-20-T002-PLAN): No Forgot your password link on the login page in T002, unknown usernames still pay a dummy argon2 verify, and the login screen is rendered in its failed-login state — the help page is T003's so the link would 404, timing should match for both failures, and the mockup shows the error alert

## T002 Build (RUN-2026-12-20-T002-BUILD)

- T002 (RUN-2026-12-20-T002-BUILD): Lockout is computed by replaying recorded failures (domain/lockout.py): the fifth failure inside a 15 minute window locks until 15 minutes after it and those failures are spent; attempts older than 30 minutes (window plus lockout) are pruned — the plan's fifth-earliest-in-window rule would unlock early when failures were spread over the window
- T002 (RUN-2026-12-20-T002-BUILD): The Log out control in the desktop sidebar is a link-styled button on the Signed in as row (icon-only below lg) and the phone drawer has a full-width outline button — the login/dashboard-empty mockup shows an inline underlined Log out beside the username, which the plan's ghost/secondary wording did not contradict

## T002 QA (RUN-2026-12-20-T002-QA)

- T002 (RUN-2026-12-20-T002-QA): A stale pre-login form posted inside a session gets 403, not a redirect; kept, not sent back — the plan's decision says logged-in requests accept only the session token, so the finding is a spec question and a later task can soften the page.
- T002 (RUN-2026-12-20-T002-QA): A locked-out login returns 400 with the fixed message 'Try again in 15 minutes.'; kept — the plan and the AT-012 test fix both the status and the exact wording, so a remaining-time message would contradict the acceptance test.

## T002 Build (RUN-2026-12-20-T002-BUILD-2)

- T002 (RUN-2026-12-20-T002-BUILD-2): Login lockout check and attempt recording are serialised by a process-wide lock and the attempt is recorded before the argon2 verify, then deleted on success — closes the concurrent-login bypass of the 5-attempt limit while keeping locked attempts unrecorded and successes not clearing failures. Assumes one server process, as the app is single-user.

## T002 QA (RUN-2026-12-20-T002-QA-2)

- T002 (RUN-2026-12-20-T002-QA-2): Login lockout serialisation is a process-wide lock, single process only; kept, not sent back — the CLI serve runs one uvicorn process on the app object with no workers and the app is single-user and self-hosted, so the lock meets AT-012 and plan criterion 4; a multi-process deployment would need a database-level guard.

## T005 Plan (RUN-2026-12-20-T005-PLAN)

- T005 (RUN-2026-12-20-T005-PLAN): Preview handle is a random url-safe string (secrets.token_urlsafe(16)) used as the pending_import primary key and in /import/preview/{id} — unguessable, and ADR-004 only says 'id'
- T005 (RUN-2026-12-20-T005-PLAN): When no uploaded file yields any transaction, POST /import re-renders the upload page with the error alert (import-error mockup) and stores nothing; when at least one file is readable the user is redirected to the preview and unreadable files get their own section with the PRD message — matches design.md state table and the task scope
- T005 (RUN-2026-12-20-T005-PLAN): A non-PDF (no %PDF- header), more than 24 files, or a file over 10 MB refuses the whole upload with status 400 and a message on the upload page; size is enforced while streaming each file in the web layer, and the service consumes uploads lazily one at a time so memory stays bounded — PRD says checked by content and while reading; wording for these messages is assumed (PRD gives none): 'You can upload up to 24 files at a time', '<name> is larger than 10 MB', '<name> isn't a PDF'
- T005 (RUN-2026-12-20-T005-PLAN): Merchant normalisation (assumed heuristics, PRD gives only examples): upper-case and collapse spaces; strip processor prefixes (SQ *, SP *, PAYPAL *, ZLR*, TST*, SMP*, PP*, LS ); cut at the first store/reference-number token when text precedes it (drops number and the location after it); drop a trailing state/country code plus the suburb word before it; when a processor prefix was stripped and 3 or more words remain, drop the last word as the suburb — covers the three PRD examples without a place-name list; never returns empty (falls back to the cleaned description)
- T005 (RUN-2026-12-20-T005-PLAN): Mockup parts that belong to later tasks are omitted: duplicates stat card/section (T008), column override and totals warning (T007), review-flag card, 'categorised automatically' row and Flagged column (M2/T009), unreadable-line count on the done page (not stored on import_batch). Recent imports card on /import is kept, built from import_batch (date, statements, period, transactions), hidden when empty
- T005 (RUN-2026-12-20-T005-PLAN): Preview rows keep statement order (the acceptance tests index rows[5:]); the first 8 show in the main table and the rest sit in a no-JS details element 'Show all N'; the amount data-testid holds only the formatted amount and the 'CR' marker is a sibling element so Site reads '$15.00' not '$15.00 CR'
- T005 (RUN-2026-12-20-T005-PLAN): The CSRF middleware buffers a form body in memory before the route sees it, so a body-size cap (24 x 10 MB + 1 MB) is added there, answering 413 — otherwise the 10 MB per-file limit would not bound memory
- T005 (RUN-2026-12-20-T005-PLAN): seed_design_dataset must feed the live server the screens test drives: split the live_server fixture so a live_app fixture exposes the FastAPI app, and the screens test wraps it in a Site(TestClient(live_app)) for seeding (create account, log in, import fictional statements), then logs the browser in with a login-only helper — Builders only works through Site, and the existing browser log_in helper would fail once the account exists

## T005 Build (RUN-2026-12-20-T005-BUILD)

- T005 (RUN-2026-12-20-T005-BUILD): The pdfminer logger is pinned to WARNING in the pdfplumber adapter module — pdfminer logs the text it reads at DEBUG, which would put statement contents in logs whenever the root level is lowered; the log-hygiene criterion needs that closed at the source
- T005 (RUN-2026-12-20-T005-BUILD): The upload route types its files as a list of UploadFile or str, and the web helper drops anything that is not a named file — browsers send an empty string part when no file is chosen, which FastAPI would otherwise reject with 422 instead of the Choose at least one PDF message
- T005 (RUN-2026-12-20-T005-BUILD): The Read statements row (file count and button) is hidden by app.js until a file is chosen and stays visible without JavaScript — matches the import-error mockup, which shows the drop zone alone, while the no-JS form still has its submit button
- T005 (RUN-2026-12-20-T005-BUILD): Screens that need the seeded history are driven through the real pages (choose files, Read statements, Import) and the preview screenshot grows the viewport to the page height first so the sticky action bar ends the page as in the mockup; all screenshots use animations disabled so button transitions are not caught half way

## T005 QA (RUN-2026-12-20-T005-QA)

- T005 (RUN-2026-12-20-T005-QA): Whole-upload refusal on the first non-PDF stays (carry-forward 3) — the plan decided that any invalid file refuses the whole upload with one message; reporting every bad file is a possible later refinement, not a defect
- T005 (RUN-2026-12-20-T005-QA): CSRF body cap of 24 x 10 MB + 1 MB stays as planned (carry-forward 1) — it bounds a path that was unbounded before this task; a tighter cap for unauthenticated or non-import posts is a follow-up, not a reason to block

## T003 Plan (RUN-2026-12-20-T003-PLAN)

- T003 (RUN-2026-12-20-T003-PLAN): A wrong current password on Settings does not count toward the login lockout — the caller is already authenticated and the lockout (ADR-006) guards the login form only
- T003 (RUN-2026-12-20-T003-PLAN): Settings saves redirect (303) to /settings?saved=display or ?saved=password and the page shows a success alert for those two whitelisted values — no toast infrastructure exists yet and post/redirect/get is the design standard
- T003 (RUN-2026-12-20-T003-PLAN): The Display card's Save button is secondary (outline) so Change password stays the one primary button in the view, as in the mockup
- T003 (RUN-2026-12-20-T003-PLAN): date_format_set_by_user is sticky on Settings: stored value OR submitted flag OR a format differing from the currency's suggestion sets it true; it is never reset to false — same rule as create-account, so the prefill JS from T001 is reused unchanged
- T003 (RUN-2026-12-20-T003-PLAN): The Export card is rendered with a disabled, aria-disabled button until T013 supplies /settings/export.csv — the task allows it to be inert and the layout must match settings.png
- T003 (RUN-2026-12-20-T003-PLAN): reset-password checks an account exists before prompting (stderr message, exit 1), validates too-short before mismatch (same order as create-account), writes errors to stderr, and --username is a boolean flag printing Username: <name> first — matches the design standard CLI section
- T003 (RUN-2026-12-20-T003-PLAN): Move the currency and date-format select option lists from routes/setup.py to web/form_options.py so Settings and Setup share them — avoids one route importing another and duplicating the lists
- T003 (RUN-2026-12-20-T003-PLAN): AT-016 (reset keeps transactions) stays skipped for T006; T003 enables the five other pending Feature 1 password tests (wrong current, other sessions logged out, forgot help page, reset mismatch, reset too short) by deleting their skip decorators only

## T003 QA (RUN-2026-12-20-T003-QA)

- T003 (RUN-2026-12-20-T003-QA): Wrong current password on Settings stays outside the login lockout; no attempt limit added — PRD F1 lockout text covers login attempts only, the caller is already authenticated, and the plan recorded this decision. Revisit as a hardening follow-up if wanted.

## T006 Plan (RUN-2026-12-20-T006-PLAN)

- T006 (RUN-2026-12-20-T006-PLAN): Omitting the month parameter shows the latest month with data in the browser, while the Site driver passes month=all for 'every month' — the task says both, so an explicit month=all value separates them
- T006 (RUN-2026-12-20-T006-PLAN): A month is unknown (falls back to latest) when malformed or outside the first-to-last month with data; an in-range month with no rows renders the empty state — keeps picker arrows and fallback consistent
- T006 (RUN-2026-12-20-T006-PLAN): Search matches description and merchant name, case-insensitive, with LIKE wildcards escaped — merchant rename in T012 should stay searchable
- T006 (RUN-2026-12-20-T006-PLAN): The phone 'To review' filter chip is omitted until flags exist (T-review work); phone filters are the same category and type selects styled as chips — no flag data exists to filter on
- T006 (RUN-2026-12-20-T006-PLAN): Rows expose id, kind, edited and note to the driver via data-id and data-kind attributes plus data-testid elements for edited and note (absent until T009/T012); purchases show no tag — avoids hidden text just for tests
- T006 (RUN-2026-12-20-T006-PLAN): The selected month is carried by a selected_month template variable that makes the nav's Dashboard, Transactions and Insights links add ?month=; only Transactions sets it now — Dashboard and Insights tasks pass it on their pages
- T006 (RUN-2026-12-20-T006-PLAN): Page size 50 as TRANSACTIONS_PAGE_SIZE in domain/thresholds.py; an out-of-range page clamps to the last page; the previous-month arrow is disabled before the earliest month with data — mirrors the next-arrow rule

## T006 Build (RUN-2026-12-20-T006-BUILD)

- T006 (RUN-2026-12-20-T006-BUILD): The merchant name in each transactions row is rendered visually hidden (sr-only) with data-testid=merchant — the mockups show only the printed description and the driver needs the merchant text; screen readers still get it
- T006 (RUN-2026-12-20-T006-BUILD): The filter form's hidden month input always carries the resolved month, including all — dropping it would silently jump an All months view back to the latest month on the next filter change

## T006 QA (RUN-2026-12-20-T006-QA)

- T006 (RUN-2026-12-20-T006-QA): Month arrows step by calendar month, not to the nearest month with data (correctness finding 4) — matches plan criterion 1 and 5 (in-range empty months show an empty state) and the design standard's month picker; not a defect, non-blocking spec question

## T007 Plan (RUN-2026-12-20-T007-PLAN)

- T007 (RUN-2026-12-20-T007-PLAN): Pending payload per file also holds extracted lines, layout signature, statement totals, effective override and user corrections — so a correction re-reads without the PDF.
- T007 (RUN-2026-12-20-T007-PLAN): Stored layout is looked up by layout_signature before reading, applied as LayoutOverride, and upserted on confirm updating only user-corrected fields — keeps an earlier choice from being wiped.
- T007 (RUN-2026-12-20-T007-PLAN): Layouts are persisted only for files the user corrected and that have a signature; no header row means nothing stored or matched — per intake ambiguity 4.
- T007 (RUN-2026-12-20-T007-PLAN): Statement credits total is compared with the sum of refund and repayment rows; purchases total with purchase rows — statement credit totals normally include payments.
- T007 (RUN-2026-12-20-T007-PLAN): Corrections are plain form POSTs to /import/correct with 303 back to the preview, swap toggles earlier/later, no-balance is one-way — works without HTMX and keeps scope small.
- T007 (RUN-2026-12-20-T007-PLAN): Totals warning is per file, advisory, and never disables Import — PRD says the import can still be confirmed.

## T007 QA (RUN-2026-12-20-T007-QA)

- T007 (RUN-2026-12-20-T007-QA): Correction that leaves a file unreadable (for example no balance column on a statement that has one) is accepted as non-blocking: the plan's Risks section explicitly says the user sees it in the preview and can cancel, no extra handling. An undo or keeping the prior reading is a candidate follow-up, not a Build rework.

## T008 Plan (RUN-2026-12-20-T008-PLAN)

- T008 (RUN-2026-12-20-T008-PLAN): Duplicates are classified when the preview is shown and again at confirm, from the stored raw rows, never stored in the payload — so a preview confirmed after another import cannot double-add, and the correction re-read keeps working on all parsed rows
- T008 (RUN-2026-12-20-T008-PLAN): When N identical rows meet M in the database, the first M rows in upload order (files in upload order) are the skipped duplicates and the rest are imported — the rule fixes only the count, and earlier rows match the older stored ones
- T008 (RUN-2026-12-20-T008-PLAN): Identical rows in two files of one upload are not de-duplicated against each other when the database has none (N counts across files, M=0 adds all N); only database matches are skipped — follows the PRD formula and the task text literally
- T008 (RUN-2026-12-20-T008-PLAN): Database counts come from one grouped query over original columns in the upload's date range, with descriptions whitespace-normalised in Python before matching — SQL cannot normalise whitespace and the range uses the (original_date, ...) index without loading rows
- T008 (RUN-2026-12-20-T008-PLAN): Not planning the mockup's 'identical purchase · both kept' row note and not changing the done page; the task asks only for the duplicates section, counts, collapse and disabled button — refine, don't expand. A 'duplicates skipped' stat card and 'N duplicates' pills are added as the mockup shows them

## T008 Build (RUN-2026-12-20-T008-BUILD)

- T008 (RUN-2026-12-20-T008-BUILD): Fixed four existing tests that re-uploaded a confirmed statement by giving the second upload a different merchant word (SAMPLE for EXAMPLE) — the duplicate rule is unchanged, only test data was made distinct

## T008 QA (RUN-2026-12-20-T008-QA)

- T008 (RUN-2026-12-20-T008-QA): Duplicate key stays (date, amount, description) without transaction type; a same-day same-amount same-description refund against a stored purchase would be skipped. Non-blocking spec question — PRD F3 defines the rule as same date, amount and description, and the plan followed it literally; revisit in a PRD change.
- T008 (RUN-2026-12-20-T008-QA): Identical rows across two files of one upload are not de-duplicated against each other when the database has none. Non-blocking spec question — PRD F3 formula is N in the upload versus M in the database, AT-030 and AT-031 do not require otherwise, and the plan recorded it as deliberate.

## T009 Plan (RUN-2026-12-20-T009-PLAN)

- T009 (RUN-2026-12-20-T009-PLAN): Learned rule values stored upper-case, single-spaced, unique on (kind, value); re-teaching a merchant updates that rule's category — avoids duplicate or contradictory rules
- T009 (RUN-2026-12-20-T009-PLAN): Starter rule category = starter_rule_setting override, else the default category row by name_key; if neither exists the rule is inactive — a starter rule never re-creates a deleted category (PRD F4)
- T009 (RUN-2026-12-20-T009-PLAN): Rule offer is the design standard's checked checkbox plus editable mono keyword (merchant pre-filled), worded 'Untick for Just this once'; server field remember_rule absent = just this once; unchanged keyword = merchant rule, edited = keyword rule, blank = merchant — task text and design standard differ, this satisfies both
- T009 (RUN-2026-12-20-T009-PLAN): Just this once changes only that transaction (no rule, no re-categorising others) — PRD F4 Bunnings example says only that transaction changes
- T009 (RUN-2026-12-20-T009-PLAN): Re-categorise rows with the same merchant (and description containing the keyword for keyword rules) that are not repayments, not categorised_by user, and are unreviewed or in Other — PRD F4 never touches hand-categorised rows
- T009 (RUN-2026-12-20-T009-PLAN): Repayments are never categorised (Other, none) and have no edit button or edit page (404) — they are not spending and the list already shows no category for them
- T009 (RUN-2026-12-20-T009-PLAN): Changing category or note does not set the edited flag — Edited marks date, amount, type and merchant changes (T012)
- T009 (RUN-2026-12-20-T009-PLAN): Rule match count = transactions whose text matches the rule regardless of precedence, counted in Python over SQL-grouped (merchant, description) rows — keeps aggregation out of a 20,000-row load
- T009 (RUN-2026-12-20-T009-PLAN): Rules list is 10 per page (mockup), Yours newest first then starters alphabetical, with q and source filters; RULES_PAGE_SIZE in thresholds.py — PRD silent on paging
- T009 (RUN-2026-12-20-T009-PLAN): Import preview shows each row's predicted category computed at view time (not stored in the pending payload); confirm recomputes — rules taught between preview and confirm apply
- T009 (RUN-2026-12-20-T009-PLAN): Starter rules match the normalised description only, whole word, and ship no invented, local or issuer names; the mockups' fictional merchants (FRESHWAY etc.) are not shipped — starter rules go to real users
- T009 (RUN-2026-12-20-T009-PLAN): Categoriser tie-break: longest keyword, then merchant-kind before keyword-kind, then lowest id (learned) or file order (starter) — deterministic results
- T009 (RUN-2026-12-20-T009-PLAN): Edit POST redirects to a validated next (starts with /transactions, not //); HTMX gets HX-Redirect because a save can change many rows; no toast built (no flash mechanism yet)
- T009 (RUN-2026-12-20-T009-PLAN): Move Pagination and its window helper to services/paging.py so the rules list reuses them — small behaviour-preserving extraction instead of importing a private helper
- T009 (RUN-2026-12-20-T009-PLAN): Site.category_options reads the edit drawer of the newest transaction; T011 may repoint the driver at its Add-rule picker since its test calls it before any import

## T009 Build (RUN-2026-12-20-T009-BUILD)

- T009 (RUN-2026-12-20-T009-BUILD): The edit form sends a hidden note_included field; the route treats an empty note as clear only when it is present — FastAPI reads an empty form value as missing, so without it a cleared textarea could not be told from an absent field (absent keeps the note).
- T009 (RUN-2026-12-20-T009-BUILD): base.html htmx-config gains responseHandling so a 400 response is swapped like a 200 (drawer validation errors show in place) while other 4xx and 5xx responses still are not swapped — htmx 2 refuses to swap error statuses by default.
- T009 (RUN-2026-12-20-T009-BUILD): Category transaction counts on the Categories card exclude repayments, which are never categorised and always sit in Other — keeps the count equal to spending transactions per category.

## T009 QA (RUN-2026-12-20-T009-QA)

- T009 (RUN-2026-12-20-T009-QA): Starter rules go inactive after a default category is renamed until T011 writes the starter_rule_setting category override: not a T009 defect, left to T011 — the plan and build record defer the override to T011 (its delete scope already names starter-rule overrides), so this is a spec question, non-blocking.

## T010 Plan (RUN-2026-12-21-T010-PLAN)

- T010 (RUN-2026-12-21-T010-PLAN): Dashboard month resolution reuses the Transactions rule: a missing, malformed, out-of-range or all month shows the latest month with data; the rule moves into domain/months.py as clamp_month so both pages share it — one rule for the shared month picker, no fork.
- T010 (RUN-2026-12-21-T010-PLAN): 12-month average window is the months from max(first data month, selected minus 12) to selected minus 1, zero-spend gap months included in the divisor; integer minor units rounded half away from zero; an empty window (selected is the first data month) shows a dash and No earlier months — intake ambiguity 10 simplest reading, no floats for money.
- T010 (RUN-2026-12-21-T010-PLAN): Change chips: vs previous month shows a dash and No earlier months when the previous month is before the first data month; the percent chip (one decimal, as the mockup shows) appears only when the baseline is positive and the change is non-zero; up is amber with an up triangle, down is green with a down triangle — the PRD is silent on missing or zero baselines.
- T010 (RUN-2026-12-21-T010-PLAN): Spend by category lists every category with at least one purchase or refund in the month, ordered by spend descending then category sort order; share is spend over total to one decimal and shown only when both are positive, else a dash; the doughnut takes only positive categories and its centre count is that number — keeps negative totals visible in the table as the PRD example needs.
- T010 (RUN-2026-12-21-T010-PLAN): Top merchants group by the effective merchant name, spend is purchases minus refunds in the month, the count shown (9x) is purchases plus refunds, only merchants with positive spend are listed, ties ordered by name, bar width is the percent of the first merchant — the PRD says top 10 by spend and nothing more.
- T010 (RUN-2026-12-21-T010-PLAN): Spend over time always shows the 12 months ending at the selected month (months before the data start are empty bars); series are the top 5 categories by positive 12-month spend plus All other categories in the chart-13 grey; negative month-category values are clamped to 0 in the bars — matches the mockup legend and the design standard.
- T010 (RUN-2026-12-21-T010-PLAN): Dashboard transactions card shows the first 8 rows of the month (DASHBOARD_TRANSACTIONS_SHOWN, assumed; 4 on phones), repayments included and muted; search and category only filter this card, through an HTMX partial with push-url and a plain GET without JavaScript; rows are read-only and View all transactions carries the month and filters — editing stays on the Transactions page, as the mockup has no edit column.
- T010 (RUN-2026-12-21-T010-PLAN): In M1 the fourth stat card (Budgets in the mockup) shows Transactions: the count of all the month's transactions with the line including N repayments — the design standard says the Budgets slot shows the Transactions count until milestone 2.
- T010 (RUN-2026-12-21-T010-PLAN): Charts get their data from a data-chart JSON attribute built in web/charts.py: values in minor units, colour indexes, and server-formatted money strings for tooltips; charts.js divides by 100 for axes, turns animation off, draws the doughnut centre as an HTML overlay, and sets data-chart-ready when drawn; Chart.js and charts.js load only on the dashboard through a new scripts block in base.html — CSP-safe, one formatter for money, testable readiness.
- T010 (RUN-2026-12-21-T010-PLAN): Phone Show all N categories and Show top 10 are buttons toggled by app.js (aria-expanded and data-expanded on the card, CSS hides rows after 5 below 768 px); without JavaScript the phone shows the top 5 — no inline script allowed, and desktop shows every row anyway.
- T010 (RUN-2026-12-21-T010-PLAN): The 20,000-transaction performance test bulk-inserts ORM rows over ten years through app.state.session_factory (after one real import creates the batch and categories) and times one warm GET /dashboard under 1 second — importing 20,000 rows through PDFs would be slow, and the ORM-row rule binds only acceptance tests.
- T010 (RUN-2026-12-21-T010-PLAN): Percentages are computed in domain/reports.py as an integer number of tenths with half-away-from-zero rounding, and shown by a new percent Jinja filter in web/formatting.py (247 becomes 24.7%) — the design standard names a percent filter, and money stays free of floats.

## T010 Build (RUN-2026-12-21-T010-BUILD)

- T010 (RUN-2026-12-21-T010-BUILD): Spend-over-time series are ranked by their 12-month sum of clamped (never negative) monthly values, and All other categories is always the sixth series, even when empty — the chart then draws exactly what the ranking used, and the legend stays at the 6 series the plan names

## T010 QA (RUN-2026-12-21-T010-QA)

- T010 (RUN-2026-12-21-T010-QA): Category Share column stays as share of the month's signed total, shown only when the category and the total are both positive; a share can pass 100% when another category is net negative — plan decision 4 chose this, the PRD is silent on the denominator, and a unit test pins it. Whether to switch to share of positive spend (so the table and doughnut agree) is left as a candidate follow-up, not a Build defect.
- T010 (RUN-2026-12-21-T010-QA): Spend over time keeps clamping negative month-category values to 0, so a bar can be taller than the month's Total card when a category is net negative — plan criterion 6 and decision 6 chose this and the design standard excludes negative totals from charts; the exact signed figures remain in the Total card and category table.

## T011 Plan (RUN-2026-12-21-T011-PLAN)

- T011 (RUN-2026-12-21-T011-PLAN): Starter rules are pinned by id (starter_rule_setting override rows) on category rename and delete — name-key resolution cannot make rules follow renames or avoid re-creating deleted categories
- T011 (RUN-2026-12-21-T011-PLAN): New categories insert before Other; Other is always last and not draggable — mockup shows Other last and it is the fallback; PRD silent
- T011 (RUN-2026-12-21-T011-PLAN): Colour palette is the 13 existing cat-N tokens; new category gets first unused index else least-used (lowest on tie) — PRD says cycles, least-used spreads colours evenly
- T011 (RUN-2026-12-21-T011-PLAN): Rule edit always asks Also re-categorise N past transactions when category or keyword changed, even for N=0, as a stateless second step that saves nothing until answered — PRD says always asks and nothing changes without Yes
- T011 (RUN-2026-12-21-T011-PLAN): Yes reuses recategorise_matching (never moves hand-categorised or reviewed transactions); N counted via a shared conditions builder so count equals moved — avoids misleading the user
- T011 (RUN-2026-12-21-T011-PLAN): An edited learned rule whose text changed becomes a keyword rule — a merchant rule is an exact merchant match so changed text can only mean description contains
- T011 (RUN-2026-12-21-T011-PLAN): Confirmations use a native dialog loaded by HTMX with full-page no-JS fallback; Up/Down move buttons accompany drag and drop — Esc and focus come free, and drag does not work by touch or keyboard
- T011 (RUN-2026-12-21-T011-PLAN): Mockup Add rule button is out of scope and no Alembic revision is added — PRD defines rules as learned or shipped with edit/delete only, and existing columns cover everything; budget removal is a documented no-op hook for M2

## T011 Build (RUN-2026-12-21-T011-BUILD)

- T011 (RUN-2026-12-21-T011-BUILD): Category and rule ids in routes use the {id:int} path convertor so a non-numeric id is 404 not 422; the auth-gate walker test now fills such a parameter with 1 — the walker requested the literal template, which an int-only path cannot match
- T011 (RUN-2026-12-21-T011-BUILD): Site.category_options falls back to the delete question's move-to picker when nothing is imported — AT-039 calls it before any import and the acceptance assertions cannot change

## T012 Plan (RUN-2026-12-21-T012-PLAN)

- T012 (RUN-2026-12-21-T012-PLAN): Repayments become editable (type changeable both ways) and deletable; T009's repayment exclusion in get_editable is lifted — a mis-typed repayment can only be fixed if it can be opened
- T012 (RUN-2026-12-21-T012-PLAN): Revert restores date, amount, type and merchant (merchant re-derived from the printed description, alias not applied) and clears Edited; category and note are kept — the original_* columns hold no category or note, and merchant has no stored original
- T012 (RUN-2026-12-21-T012-PLAN): The Edited flag is set when a save changes the date, amount, type or merchant of that transaction; a rename-all renames the other transactions without marking them Edited (like a future alias import) — only the transaction the user edited shows Edited and can be reverted
- T012 (RUN-2026-12-21-T012-PLAN): merchant_alias stores source_key (upper-cased, single-spaced) and target_name (as typed); applied in imports._classify so preview and confirm agree, before rules run; learned merchant rules follow by value rewrite (merging into an existing rule on a clash); merchant-rule SQL compares upper(merchant) so mixed-case aliased names still match
- T012 (RUN-2026-12-21-T012-PLAN): Validation: amount is a positive decimal in major units (at most 2 decimals, at most 9,999,999.99); date must be an ISO date from 2000-01-01 to 366 days after today (Clock); merchant 1-255 characters after trimming and collapsing spaces; messages: Enter a valid date / Date is out of range / Enter an amount greater than zero / Amount is too large / Enter a merchant name / Choose a type; all field errors are reported together and nothing is saved
- T012 (RUN-2026-12-21-T012-PLAN): The rename question is rendered as a native confirm dialog inside the drawer response (opened by a small app.js hook), returned with status 200 and nothing saved until the user answers via submit buttons named rename=all or rename=one; a transaction that is the only one with its merchant gets the singular wording 'Rename the transaction from X, and future ones, to Y?'; edit fields arrive together flagged by details_included so older posts (category/note only) still work
- T012 (RUN-2026-12-21-T012-PLAN): Changing type: into repayment sets the category to Other (categorised_by none) and ignores any rule offer; out of repayment re-runs the categoriser unless the user had categorised it by hand; deleting a transaction and removing an alias are single POSTs (delete has a confirm dialog, alias delete is a plain button); Edited transactions show an always-visible 'Original: date · amount · type · merchant' line rather than a hover-only tooltip so it is accessible and readable by the driver

## T012 Build (RUN-2026-12-21-T012-BUILD)

- T012 (RUN-2026-12-21-T012-BUILD): Rename answer is re-asked for an unknown rename value; Enter in the edit form saves because a hidden default submit button precedes Revert; a rule keyword left at the old merchant name is treated as the merchant once renamed — keeps the pre-filled offer meaning the new name

## T012 QA (RUN-2026-12-21-T012-QA)

- T012 (RUN-2026-12-21-T012-QA): Edited badge stays after an edit that restores the original values — the recorded decision sets edited when a save changes date, amount, type or merchant and only Revert clears it; the user can press Revert to original, so no change requested

## T014 Plan (RUN-2026-12-21-T014-PLAN)

- T014 (RUN-2026-12-21-T014-PLAN): Healthcheck uses Python urllib against /healthz — slim image has no curl and extra packages widen the attack surface
- T014 (RUN-2026-12-21-T014-PLAN): Compose defaults SPEND_TRACKER_SECURE_COOKIES to false and SECRET_KEY to empty — an empty bool would fail settings parsing while an empty secret falls back to /data/secret_key
- T014 (RUN-2026-12-21-T014-PLAN): Create and chown /data to app before VOLUME — a new named volume inherits ownership so UID 10001 can write without root
- T014 (RUN-2026-12-21-T014-PLAN): CI Docker check is a separate non-required docker job, validate untouched — validate is a required check by name
- T014 (RUN-2026-12-21-T014-PLAN): Static Docker/compose tests use text and regex checks with no new YAML dependency — keeps dependencies minimal
- T014 (RUN-2026-12-21-T014-PLAN): Builder runs build_assets.py with the dev group then re-syncs --no-dev --no-editable — puts compiled assets in the wheel and keeps dev tools out of runtime
- T014 (RUN-2026-12-21-T014-PLAN): Remove unused PENDING constant along with the skip decorators in test_f09_docker.py — it is dead code and not an assertion; THIRD_PARTY_NOTICES licences come from installed metadata, not memory

## T014 QA (RUN-2026-12-21-T014-QA)

- T014 (RUN-2026-12-21-T014-QA): Compose publishes the port on all interfaces and README documents docker compose pull as the upgrade path; kept as specified — PRD F9/F10 and the plan prescribe SPEND_TRACKER_PORT:8000 mapping and pull-based upgrade; localhost binding and a publish workflow are follow-ups, not blockers

## T013 Plan (RUN-2026-12-21-T013-PLAN)

- T013 (RUN-2026-12-21-T013-PLAN): The delete-import question counts the transactions still in that import (live count), while the history columns show the import_batch counts — the question must say what will really be deleted, and the task note forbids recounting the history columns
- T013 (RUN-2026-12-21-T013-PLAN): Routes are GET /import/history, GET and POST /import/history/{batch_id}/delete (dialog via HTMX, full page without it); a successful delete redirects 303 to /import/history?deleted=1, which shows the success alert Import deleted. You can import its statements again. — mirrors the transaction delete pattern from T012 and keeps post/redirect/get
- T013 (RUN-2026-12-21-T013-PLAN): Import history lists every import newest first on one page with no pagination — one import per statement month gives about 120 rows in 10 years, well under the 50-row page size problem
- T013 (RUN-2026-12-21-T013-PLAN): The import time is shown as the date in the account's date format plus HH:MM UTC, through a new time_utc Jinja filter — the app stores UTC and has no time-zone setting, so labelling it UTC is the only honest server-rendered option
- T013 (RUN-2026-12-21-T013-PLAN): Each history row shows its counts as one Transactions cell worded 7 imported, 0 duplicates (1 duplicate when singular) — the PRD example uses exactly this wording
- T013 (RUN-2026-12-21-T013-PLAN): CSV columns are ID, Date, Description, Merchant, Category, Type, Amount, Display amount, Note, Edited, Original date, Original amount, Original type, Import ID; dates ISO YYYY-MM-DD, Amount the positive stored hundredths as an exact two-decimal number without symbol or separators, Type carries the sign, Display amount uses the money formatting with refunds negative as in the UI — ISO dates and unsigned amounts round-trip unambiguously and are never caught by the minus-sign formula escape, while Display amount gives the account's currency formatting the task asks for
- T013 (RUN-2026-12-21-T013-PLAN): The CSV starts with a UTF-8 byte order mark, rows ordered by date then id, streamed in chunks of 500 rows — spreadsheets need the BOM to show currency symbols and the real minus sign, and chunking keeps 20,000 rows out of memory
- T013 (RUN-2026-12-21-T013-PLAN): Formula escaping prefixes an apostrophe to every cell that starts with exactly one of the four ADR-004 characters (=, +, -, @), applied to all cells uniformly — matches the ADR wording and needs no per-column knowledge
- T013 (RUN-2026-12-21-T013-PLAN): The Import page links to the history with an always-visible ghost link Import history in its page header, and each history row has a secondary Delete this import button that opens the confirm dialog with a danger Delete button — reachable even with no recent imports, and follows the design rule that destructive actions are confirmed in a dialog
- T013 (RUN-2026-12-21-T013-PLAN): A new ImportNotFoundError with message That import doesn't exist backs a 404 for an unknown batch on both the GET question and the POST delete — same shape as TransactionNotFoundError and CategoryNotFoundError

## T013 Build (RUN-2026-12-21-T013-BUILD)

- T013 (RUN-2026-12-21-T013-BUILD): Removed the now-unused pytest import from test_f08_editing.py along with AT-050's skip decorator — ruff F401 fails lint otherwise; no assertion, input or expected text changed
- T013 (RUN-2026-12-21-T013-BUILD): time_utc filter takes timezone-aware datetimes only (converts with astimezone to UTC) — stored values come from UtcDateTime and are always aware, and a naive branch would be untestable under the DTZ rules

## T013 QA (RUN-2026-12-21-T013-QA)

- T013 (RUN-2026-12-21-T013-QA): CSV formula escaping stays limited to cells starting with =, +, - or @ and does not also prefix a leading tab or carriage return — ADR-004 and T013 AC9 name exactly those four and say other cells are unchanged; widening it to the OWASP list is a spec change for a later task, not a T013 defect
- T013 (RUN-2026-12-21-T013-QA): Import history shows the Import deleted alert for any request with deleted=1, including a bookmarked or hand-typed URL — this is the recorded post/redirect/get decision that mirrors T012 transaction delete; the message is harmless and carries no data, so it stays

## Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM1)

- Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM1): M2 is planned as 13 tasks (T015 to T027) in three epics: E6 anomaly review (T016 to T019), E7 insights and budgets (T020 to T024), E8 M1 hardening (T015, T025 to T027). The roadmap's estimate of about 6 was too small: Features 5 and 7 each split into half-day vertical slices, and the review page, rules and budgets each need their own migration and UI. The milestone is resized to large.
- Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM1): Where the PRD is silent, M2 tasks fix these assumptions and say so in their text: repayments are never flagged; the amount and new-merchant checks use purchases only; recurring for the F5 price check means 3 earlier charges 25 to 35 days apart; recommendations need 3 calendar months with data up to the selected month; the Suggest budgets average is the 3 months ending at the selected month divided by 3; biggest risers skip merchants whose category already has a creep recommendation so the total is not double counted; the subscriptions audit carries no saving of its own, the category call-out and New this quarter notes do; dismissal reinstates on any change of the stored amount. QA confirms each against the PRD.
- Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM1): M1 follow-ups become four E8 tasks (T015, T025, T026, T027) instead of one per note; related notes are bundled and the T010 dashboard polish rides with T024, the T013 stale-tab handler with T017. Dropped as low value or needing a human ruling: database-level lockout guard, change-password rate limit, reset-password Ctrl-C handling, new-equals-current password, shift_month year clamp, month arrows skipping empty months, optional identical-purchase note, widening CSV formula escape (needs an ADR-004 amendment), image digest nit beyond T027.

## T015 Plan (RUN-2026-12-21-T015-PLAN)

- T015 (RUN-2026-12-21-T015-PLAN): Register normalise_text as SQLite function st_key and use it for all SQL merchant and search matching; no stored folded column, no Alembic revision — one key function on both sides, no write path can leave a column stale, stored rule and alias keys stay valid
- T015 (RUN-2026-12-21-T015-PLAN): recategorise_matching and preview_rule_edit share one path: SQL narrows candidates, Categoriser.assign decides the winner by rule_ref; an unsaved rule gets a sentinel id — so the previewed count always equals the moved count and existing callers keep working
- T015 (RUN-2026-12-21-T015-PLAN): Keyword over 255 characters is refused with 'Keyword must be 255 characters or fewer' instead of truncated — PRD has no wording, modelled on the category name message; silent truncation made a broader rule than typed
- T015 (RUN-2026-12-21-T015-PLAN): safe_next in categories and transactions becomes one shared same_site_path requiring the section path then end, slash or question mark, and no dot-dot segment — closes the /categoriesfoo and /transactionsfoo follow-ups
- T015 (RUN-2026-12-21-T015-PLAN): Use hx-disabled-elt='find button[type=submit]' on the rule form, not the literal 'this' — the attribute is on the form, which disabling does nothing for; matches the other two drawer forms
- T015 (RUN-2026-12-21-T015-PLAN): Non-numeric colour_index on category edit gives 'Choose a colour' (400); invalid or missing starter-toggle enabled gives a bare 400; a rejected non-existent category re-renders as an empty 'Choose a category' option; Other-protected on HTMX returns a 400 error fragment — only crafted or stale requests reach these, so existing wording is reused

## T015 Build (RUN-2026-12-21-T015-BUILD)

- T015 (RUN-2026-12-21-T015-BUILD): Keyword length check in save_edit runs only when the category changes and remember_rule is on — a long keyword typed but unused (unchanged category) should not block saving a note

## T016 Plan (RUN-2026-12-21-T016-PLAN)

- T016 (RUN-2026-12-21-T016-PLAN): flag_batch(session, clock, batch_id) is a plain function that does not commit and is called by confirm_import before its single commit — keeps one unit of work and lets T018 and T019 extend it without editing confirm_import
- T016 (RUN-2026-12-21-T016-PLAN): Flag params are stored as plain ints and strings (multiple, category, threshold_minor, signed change_percent) and worded at read time in the account currency — wording follows the currency setting and T018/T019 only write numbers
- T016 (RUN-2026-12-21-T016-PLAN): new_merchant flag wording shows the threshold (over $150), not the transaction amount — keeps the reason stable and avoids repeating amounts
- T016 (RUN-2026-12-21-T016-PLAN): Review list is paginated at 50 and shows only the 'To review N' tab — see plan Decisions section
- T016 (RUN-2026-12-21-T016-PLAN): Import-done flag heading uses the task's 'N transactions flagged' wording, not the mockup's 'N to review'; the mockup's 'Categorised automatically' row is not built — see plan Decisions section
- T016 (RUN-2026-12-21-T016-PLAN): Nav count is a per-request-cached Jinja global counting distinct flagged unreviewed transactions; flag queries live in db/repositories/flags.py — see plan Decisions section

## T016 Build (RUN-2026-12-21-T016-BUILD)

- T016 (RUN-2026-12-21-T016-BUILD): ReviewItem.reasons carries Reason(code, text) instead of plain strings — the chip icon depends on the code, and T018/T019 chips need it

## T016 QA (RUN-2026-12-21-T016-QA)

- T016 (RUN-2026-12-21-T016-QA): Review badge uses text-white on bg-ui-warning: accepted, not a violation of colours-only-from-tokens — the design standard names white text on the amber nav badge as the one exception. The arbitrary text-[10px] size is a Low non-blocking cleanup (no 10px token exists).

## T017 Plan (RUN-2026-12-21-T017-PLAN)

- T017 (RUN-2026-12-21-T017-PLAN): Saving a changed category always marks the card reviewed; one Mark reviewed button submits category, rule choice and note together — task says saving a category also marks it reviewed and the mockup has one button
- T017 (RUN-2026-12-21-T017-PLAN): Extract rules.set_user_category from save_edit and call it from both save_edit and the review service — satisfies the do-not-reimplement note without dragging edit-drawer validation into review
- T017 (RUN-2026-12-21-T017-PLAN): Flag sweep is one repository DELETE of uncategorised flags on rows whose categorised_by is not none, called from set_user_category, recategorise_matching and the ends of save_edit and revert_edit — one statement at the service choke points
- T017 (RUN-2026-12-21-T017-PLAN): Undo clears reviewed only and answers HX-Redirect to /review — restores the card in order, the empty-state case and the badge from 0 without client-side rendering; rules and category stay
- T017 (RUN-2026-12-21-T017-PLAN): Nav badge and tab count are updated in JS from an HX-Trigger review-changed payload; dashboard callout uses the existing unreviewed_count global with singular wording at 1 — avoids new route parameters and queries
- T017 (RUN-2026-12-21-T017-PLAN): Reviewing an unknown, already-reviewed or unflagged transaction is a 404; the reviewed field is optional so a note can be saved alone and the card stays — task requires 404 for stale cards; driver needs note-only

## T017 Build (RUN-2026-12-21-T017-BUILD)

- T017 (RUN-2026-12-21-T017-BUILD): Undo only requires the transaction to be reviewed, not flagged — a category change sweeps the card's own flag, so a flag check would make Undo 404 after the very action it reverses

## T017 QA (RUN-2026-12-21-T017-QA)

- T017 (RUN-2026-12-21-T017-QA): Undo after a category change keeps the category and rule and the card does not return; accepted as a non-blocking spec question — the plan's 'card is back' and 'sweep clears the flag' conflict for that path, the PRD has no Review Undo, and the toast still reverses 'reviewed'. Follow-up: make the toast wording or Undo behaviour match.

## T018 Plan (RUN-2026-12-21-T018-PLAN)

- T018 (RUN-2026-12-21-T018-PLAN): Unusual-amount chip shows the threshold multiple (3), not the actual ratio — PRD AT-054 flags 210.00 against a 50.00 median (4.2x) and expects '3× your usual Groceries spend'; the task says the multiple is shown as a whole number
- T018 (RUN-2026-12-21-T018-PLAN): Median window is purchases only in the same category dated from 12 calendar months before the transaction up to the day before it, including earlier rows of the same import — PRD says previous 12 months; refunds and repayments are not usual spend
- T018 (RUN-2026-12-21-T018-PLAN): median() returns a Fraction and amounts stay integer minor units — avoids floats for money while an even-count median can be x.5 hundredths
- T018 (RUN-2026-12-21-T018-PLAN): has_history adds 3 calendar months to the earliest date clamping to the month end (30 Nov + 3 months = 28 Feb), true when on_date >= that; earliest is over all transaction types in the database including the importing batch — matches AT-058 and the 10 Nov/10 Feb boundary
- T018 (RUN-2026-12-21-T018-PLAN): New-merchant threshold is NEW_MERCHANT_MIN_MINOR=15000 hundredths for every currency, strictly over, because amounts are always stored in hundredths (JPY too); first means lowest (date, id) among all rows of that merchant name in the database — any earlier row of any type makes it known
- T018 (RUN-2026-12-21-T018-PLAN): flag_batch returns the count of distinct transactions newly flagged for any reason and stays idempotent by skipping (transaction, code) pairs already flagged — keeps the existing contract and the unique constraint safe

## T018 QA (RUN-2026-12-21-T018-QA)

- T018 (RUN-2026-12-21-T018-QA): Same-day rows are excluded from the unusual-amount median window — the plan and acceptance criteria say earlier than its date and the day before the transaction; the carry-forward finding is a spec question, not a defect, and is non-blocking
- T018 (RUN-2026-12-21-T018-QA): New-merchant first position counts rows of every type, and the unusual-amount check also runs on the Uncategorised fallback category — both follow the plan (all rows in the database; recorded risk on Other) so these are non-blocking spec questions
- T018 (RUN-2026-12-21-T018-QA): The 1.0 s wall-clock assertion in test_flag_performance stays — the plan requires it and mirrors the dashboard performance test; flakiness risk is non-blocking

## T019 Plan (RUN-2026-12-21-T019-PLAN)

- T019 (RUN-2026-12-21-T019-PLAN): Recurring = last 3 earlier purchases from the merchant with every consecutive gap 25 to 35 days inclusive (trailing run, not the whole history) — keeps the task's assumed rule while an old one-off charge does not disable detection and only 3 rows are sliced per check
- T019 (RUN-2026-12-21-T019-PLAN): Earlier charges are those strictly before by (date, id), including rows of the same import, and the new charge's own gap is not tested — AT-055 imports six months in one batch before July, and the task defines recurrence from earlier charges only
- T019 (RUN-2026-12-21-T019-PLAN): similar_amount is relative to the earlier amount in integer maths and the flag fires when not similar at 10%, so exactly 10% is not flagged; the shown percent is rounded half away from zero (11.8% shows 12%) — no floats for money, and the exact test keeps the boundary correct

## T019 Build (RUN-2026-12-21-T019-BUILD)

- T019 (RUN-2026-12-21-T019-BUILD): Alternate the 10th and 25th in the shared _history test helper so its merchant is not recurring — the new price-change check would otherwise flag the large later purchases that six earlier unusual-amount tests use, and those tests' assertions must not change

## T019 QA (RUN-2026-12-21-T019-QA)

- T019 (RUN-2026-12-21-T019-QA): Price-change check does not test the new charge's own gap to the previous one, and the baseline is the single latest earlier charge — both follow the plan's recorded decisions and the task text (recurrence from earlier charges only), so the correctness findings are spec questions, non-blocking; a follow-up may add the cadence test and a baseline-agreement test

## T020 Plan (RUN-2026-12-21-T020-PLAN)

- T020 (RUN-2026-12-21-T020-PLAN): Render only existing sections (ranked list, total); no placeholder cards for rules from T021 to T023 — placeholders would claim nothing to show for unbuilt features
- T020 (RUN-2026-12-21-T020-PLAN): Fee matching uses original description; purchases are charges, refunds reduce the 12-month total, repayments ignored — matches the spend definition used by reports
- T020 (RUN-2026-12-21-T020-PLAN): Fees & Interest category found by the default name's name_key and may be absent; keywords always apply — no stable key column exists and PRD requires survival of rename or delete
- T020 (RUN-2026-12-21-T020-PLAN): Fees saving window is the selected month plus the 11 before it; no recommendation when the month has no matching purchases or the 12-month net total is not positive — whole months of 12 convention
- T020 (RUN-2026-12-21-T020-PLAN): Tips by kind: interest gets pay-in-full, foreign or international fees get the no-foreign-fee card tip, others a general pay-on-time tip, each shown once — PRD names two tips and the task ties the tip to the kind found
- T020 (RUN-2026-12-21-T020-PLAN): Months of data = distinct calendar months with transactions up to and including the selected month; gaps do not count — task wording says calendar months with transactions
- T020 (RUN-2026-12-21-T020-PLAN): Recommendation holds placeholder text plus amounts, rendered by an insight_text filter with money and compact_money — keeps money formatting out of services while allowing PRD titles with amounts
- T020 (RUN-2026-12-21-T020-PLAN): Declare all seven rules' thresholds now with names distinct from the Feature 5 flag constants, wiring only fees and the history minimum — task asks for one place for all thresholds
- T020 (RUN-2026-12-21-T020-PLAN): Empty database shows an empty state with Import button and no picker; month with no recommendation shows one muted line; screens seed adds a November INTEREST CHARGED row — uses existing empty-state component and gives the screenshot content

## T020 QA (RUN-2026-12-21-T020-QA)

- T020 (RUN-2026-12-21-T020-QA): Fees saving stays the 12-month net total ending at the selected month, although the title shows only the month's total — the task scope fixes the saving as the 12-month total; a clarifying label is a possible follow-up, not a Build rework

## T021 Plan (RUN-2026-12-21-T021-PLAN)

- T021 (RUN-2026-12-21-T021-PLAN): Category creep and riser averages use the dashboard's average_window: up to 12 calendar months before the selected month, none before the first month with data, months without spend count as 0 — reuses the existing 12-month average definition so Dashboard and Insights agree
- T021 (RUN-2026-12-21-T021-PLAN): A negative monthly category or merchant total counts as 0 in the average, and a category whose selected-month total is 0 or negative never creeps — applies the task's 'negative category totals are ignored' the same way the charts clamp them
- T021 (RUN-2026-12-21-T021-PLAN): Category creep needs a positive 12-month average; the 20 percent test is the exact integer comparison excess*100 > average*20 on the rounded average, and the shown percent is whole, rounded half away from zero — 'N% above' is undefined with no history, and the PRD says more than 20% with whole percentages in insights
- T021 (RUN-2026-12-21-T021-PLAN): Frequent small purchases: the count, the amount shown and the saving all use only that merchant's purchases under 25.00 in the month, refunds ignored; saving = total x 6 — equals the PRD's month total in its example and keeps the title's count and amount consistent
- T021 (RUN-2026-12-21-T021-PLAN): A biggest riser must have positive spend in at least one month of its averaging window — otherwise a one-off purchase at a new merchant would claim its whole amount x 12 as a saving
- T021 (RUN-2026-12-21-T021-PLAN): Biggest risers skip, before the top 3 are picked, any merchant with a selected-month transaction in a category that has a category-creep recommendation (task assumption) and any merchant that already has a frequent-small-purchases recommendation — the same money is not counted twice in the total, and up to 3 risers still show
- T021 (RUN-2026-12-21-T021-PLAN): Biggest riser saving is increase x 12 (task assumption), worded 'You spent X more at MERCHANT than your 12-month average' with 'M this month · average A' — the PRD gives neither; this mirrors the creep wording and the mockup's detail line
- T021 (RUN-2026-12-21-T021-PLAN): Creep results appear in the ranked Recommendations list and also in the mockup's 'Above your usual' card below it, shown only with enough history, in a two-column grid whose second slot is left for T023 Budgets, with data-testid above-usual instead of recommendation; small purchases and risers appear only in the ranked list — the design standard puts the ranked list above the mockup sections, the mockup has no section for rules 4 and 6, and the test driver must not count creep twice
- T021 (RUN-2026-12-21-T021-PLAN): Recommendation keys: creep uses the category id, small purchases and risers use the effective merchant name; names, counts and percentages are put into title templates literally with braces escaped — stable keys for T024 dismissing, and insight_text formats every integer placeholder as money
- T021 (RUN-2026-12-21-T021-PLAN): Correct the thresholds.py comments on RISER_COUNT and RISER_MIN_INCREASE_MINOR to say merchants against their 12-month monthly average, values unchanged — the current comments say categories and previous month, which contradicts PRD rule 6

## T021 Build (RUN-2026-12-21-T021-BUILD)

- T021 (RUN-2026-12-21-T021-BUILD): Category creep skips the Other category (is_other) — Other is the catch-all for unmatched payments, so its growth is not a spending habit; and AT-061/AT-065 (frozen) put unmatched history and cafe purchases in Other, where a creep card would otherwise shadow the small-purchases card. The plan assumed Other had no history there.

## T021 QA (RUN-2026-12-21-T021-QA)

- T021 (RUN-2026-12-21-T021-QA): Small purchases inside a creeping category can both count in the total saving; accepted for now — the task scopes the double-count skip to risers (plan decision 7, recorded risk), AT-070 checks only order and sum consistency; revisit in T022 ranking.

## T022 Plan (RUN-2026-12-21-T022-PLAN)

- T022 (RUN-2026-12-21-T022-PLAN): Subscription similarity is a cent-rounded 10% band above the lowest amount, not T019's similar_amount — the task's boundary (18.69 inside, 18.70 outside 16.99) only holds that way
- T022 (RUN-2026-12-21-T022-PLAN): A merchant's charge for a month is its largest purchase that month; refunds and repayments ignored — stops a refund or double charge distorting the monthly cost
- T022 (RUN-2026-12-21-T022-PLAN): A recurring payment must also be charged in the selected month and its cost is that month's charge — stopped subscriptions are not current costs, and a raised price shows the real cost
- T022 (RUN-2026-12-21-T022-PLAN): Audit, call-outs, new notes and price rises run regardless of enough_history — the task says they apply from the first month possible
- T022 (RUN-2026-12-21-T022-PLAN): Audit, category call-out and New this quarter are separate recommendation entries; only the audit has no saving, and a new subscription inside a call-out gets no second entry; Other is never called out — nothing counted twice
- T022 (RUN-2026-12-21-T022-PLAN): Recurring and Price rises cards are not recommendation elements (like Above your usual); subscription-row lives in the Recurring card for T024; dismiss test stays pending — avoids duplicate entries in the ranked list
- T022 (RUN-2026-12-21-T022-PLAN): Candidate query covers 19 months for merchants billed in the selected month — enough to see the recurring run before the oldest allowed rise without loading all history
- T022 (RUN-2026-12-21-T022-PLAN): Price rise needs a prior recurring run, takes the newest rise in the 12 months, requires the selected month still above the old level, increase = new minus old — one entry per merchant

## T022 Build (RUN-2026-12-21-T022-BUILD)

- T022 (RUN-2026-12-21-T022-BUILD): Existing history-rule unit and integration tests now filter out subscription and price rise entries, and the insights screens seed six monthly payments — a merchant billed every month with a jump is now correctly a recurring payment with a price rise, so the old data sets legitimately gain those entries; acceptance assertions untouched.

## T022 QA (RUN-2026-12-21-T022-QA)

- T022 (RUN-2026-12-21-T022-QA): Price-rise savings may overlap a category call-out or new-subscription saving for the same merchant in the headline total; accepted as non-blocking and left for a follow-up — the plan defines each saving independently (call-out = cancel all, price rise = increase x 12) and AT-070 only requires total = sum of listed savings. A recurring payment is accepted with any selected-month charge when a 3-of-4 run exists in the window, as the plan specifies, so that a rise in the selected month still lists at its new price.

## T023 Plan (RUN-2026-12-21-T023-PLAN)

- T023 (RUN-2026-12-21-T023-PLAN): Over budget means spend strictly greater than budget; equal is on track — task requires equal and one-minor-unit-over to differ
- T023 (RUN-2026-12-21-T023-PLAN): Suggestions use the 3 calendar months ending at the selected month divided by 3 even with fewer months; totals <= 0 or proposals rounding to 0 get no row — a zero budget is invalid and noise otherwise
- T023 (RUN-2026-12-21-T023-PLAN): Suggest budgets is a page state of Insights (?suggest=1) with one all-or-nothing bulk POST, blank rows skipped not cleared — nothing stored until Save, works without JS, never silently deletes a budget
- T023 (RUN-2026-12-21-T023-PLAN): No budget recommendation is added to the ranked list; budgets show only as the Insights card and dashboard highlights — PRD gives no saving estimate to rank and the task scope names none
- T023 (RUN-2026-12-21-T023-PLAN): Inline budget errors reply 400 and are swapped by a htmx:beforeSwap hook scoped to [data-swap-errors] — keeps the standard's 400 for form errors while showing the hint inline
- T023 (RUN-2026-12-21-T023-PLAN): Under-budget bars are capped at 99% so a full bar means at or over budget; Other may have a budget as in the mockup — avoids a misleading 100% bar when slightly under
- T023 (RUN-2026-12-21-T023-PLAN): Dashboard Budgets stat reads N over budget, On track or No budgets set, and rows say 'X over budget' in compact money — task and PRD wording win over the mockup's shorter '1 over' and 'X over'

## T023 Build (RUN-2026-12-21-T023-BUILD)

- T023 (RUN-2026-12-21-T023-BUILD): Budget field posts on change and on submit (hx-trigger change, submit) — Enter in the field then works the same with JS as without it, and the double fire on Enter is an idempotent save
- T023 (RUN-2026-12-21-T023-BUILD): Categories page grid changed from 5fr/7fr to 11fr/12fr and each row shows its transaction count under the name — the budget field no longer fits on the row beside the move, edit and delete buttons in the narrower card

## T024 Plan (RUN-2026-12-21-T024-PLAN)

- T024 (RUN-2026-12-21-T024-PLAN): Aggregate subscription entries (audit, category call-out) get no Not relevant button; members are dismissed from rows or the new: note — task keys subscriptions by merchant and an aggregate has none
- T024 (RUN-2026-12-21-T024-PLAN): Dismissed subscriptions are removed before recommendations are built; stored amount is monthly_minor for subscriptions and saving_minor for other kinds, exact-equality compare; kinds are independent — task requires hidden everywhere incl. totals and any change reinstates
- T024 (RUN-2026-12-21-T024-PLAN): Dismiss route resolves the amount server-side from an unfiltered report (404 on unknown key); HTMX re-renders one #insights-content region plus an out-of-band toast with Undo — avoids forged amounts and needs no new JS
- T024 (RUN-2026-12-21-T024-PLAN): Fees dismissal key stays 'fees' (rule yields one recommendation); dashboard card sits after Transactions, shows only entries with a saving, no dismiss button; top_recommendations skips budgets; share uses positive-spend denominator and 0.0% chip is suppressed in service; PHONE_LIST_SHOWN exposed as Jinja global

## T024 QA (RUN-2026-12-21-T024-QA)

- T024 (RUN-2026-12-21-T024-QA): Audit and per-category call-out entries carry no Not relevant button, and the fees key stays fees: accepted against every recommendation in the PRD and AT-071 — the PRD example is a subscription or merchant dismissed by its amount, aggregates have no single merchant or amount key, and their members are dismissible from the subscription rows; fees is a single recommendation

## T025 Plan (RUN-2026-12-21-T025-PLAN)

- T025 (RUN-2026-12-21-T025-PLAN): Password maximum is 128 characters with message 'Password must be at most 128 characters' — the PRD sets no maximum; 128 fits any passphrase and bounds argon2 work.
- T025 (RUN-2026-12-21-T025-PLAN): Form body cap is 64 KB; the large upload cap applies only to POST /import with an already-resolved session — session middleware runs before CSRF, so the choice needs no body read.
- T025 (RUN-2026-12-21-T025-PLAN): Body cap also enforced for header-token (HTMX) requests via Content-Length check and a limited receive wrapper — otherwise they would bypass the cap.
- T025 (RUN-2026-12-21-T025-PLAN): Multipart import CSRF token stays in the body and is checked after buffering, for logged-in users only — a header token would need JS on a plain form; login is checked first so unauthenticated clients cannot force big buffers.
- T025 (RUN-2026-12-21-T025-PLAN): Concurrent set-up handled by a process lock around check+insert+commit plus IntegrityError mapped to AccountExistsError (404) — lock covers one process, fallback covers others.
- T025 (RUN-2026-12-21-T025-PLAN): Secret key written via temp file then os.link for a missing file, os.replace only for a blank file — link never overwrites a key a concurrent process just wrote.
- T025 (RUN-2026-12-21-T025-PLAN): Expired sessions pruned at login, not startup — no lifespan change and covers long-running instances.
- T025 (RUN-2026-12-21-T025-PLAN): POST /login while logged in accepts the pre-login double-submit token and redirects to /dashboard before any password check — the stale form was valid when rendered, and no lockout attempt should be recorded.
- T025 (RUN-2026-12-21-T025-PLAN): no-store and Vary: Cookie set on every response except /healthz and /static — simpler than classifying authenticated HTML and covers HTMX fragments, redirects and the CSV export.
- T025 (RUN-2026-12-21-T025-PLAN): Password length in JS counts code points ([...value].length) and reads the minimum from data-min-length — matches Python len and removes the duplicate constant.

## T025 Build (RUN-2026-12-21-T025-BUILD)

- T025 (RUN-2026-12-21-T025-BUILD): Over-cap header-token bodies are replaced with the 413 page by the CSRF middleware when its limited receive trips, not by catching BodyTooLargeError — FastAPI turns any non-FastAPI exception from body parsing into a 400 and BaseHTTPMiddleware wraps it in an ExceptionGroup, so the plan's catch cannot see it; the middleware flags the overflow and swaps whatever response the route sends

## T025 QA (RUN-2026-12-21-T025-QA)

- T025 (RUN-2026-12-21-T025-QA): Concurrent set-up is guaranteed within one process only; the multi-process IntegrityError fallback covers the same username only — the app is a single-user, single-process deployment (one uvicorn worker), the unique constraint is on username, so a second process with a different username is an accepted limit, recorded as a non-blocking follow-up not a rework

## T026 Plan (RUN-2026-12-21-T026-PLAN)

- T026 (RUN-2026-12-21-T026-PLAN): Cap the trailing whole-number run for zero-decimal currencies at the first two tokens (amount plus balance) and never read a leading-zero whole number as an amount — the task asked for a cap without a number; store codes are printed with leading zeros
- T026 (RUN-2026-12-21-T026-PLAN): Totals fallback needs exactly one fallback label on the line and takes the first amount after it; Total-purchases and Total-credits patterns unchanged — removes the footer defect without altering T007 behaviour
- T026 (RUN-2026-12-21-T026-PLAN): Skip extract_tables when any page text line is header-like, sharing one is_header_line with the layout signature — the extractor does not know the date format so cannot reproduce the before-first-dated-line rule
- T026 (RUN-2026-12-21-T026-PLAN): A refused or empty-re-read correction answers 400 and re-renders the preview with a callout in that file's section, with plain messages (That correction doesn't apply to this statement; That change would leave no transactions, so the previous reading was kept) — form-error convention, no flash storage, PRD gives no wording
- T026 (RUN-2026-12-21-T026-PLAN): Clearing a stored layout deletes the row at once via POST /import/layout/clear and re-reads the file with no override or corrections — immediate, visible effect and confirm will not re-save dropped corrections
- T026 (RUN-2026-12-21-T026-PLAN): Duplicates scenario for import-preview reuses an already-imported November line inside the December design statement — rows to import stay at 10, no new layout, no change to duplicate behaviour

## T026 Build (RUN-2026-12-21-T026-BUILD)

- T026 (RUN-2026-12-21-T026-BUILD): Layout upsert and delete call session.expire_all() after executing core statements — the SQL bypasses the identity map, so a StatementLayout loaded earlier in the unit of work would otherwise be stale for find_by_signature.
- T026 (RUN-2026-12-21-T026-BUILD): clear_layout re-reads the file first and deletes the stored row only after the re-read succeeds — so an empty re-read leaves both the preview and the stored layout untouched, with no rollback needed.

## T026 QA (RUN-2026-12-21-T026-QA)

- T026 (RUN-2026-12-21-T026-QA): Finding 1 (trailing whole-number run keeps the first two) is a spec question, not a defect: plan criterion 1 fixes 'the first two of the run'; a store code is assumed to follow amount and balance. A code before the amount in a zero-decimal line is a documented limit fixed by the no-balance correction — non-blocking, follow-up candidate
- T026 (RUN-2026-12-21-T026-QA): Finding 2 (extract_tables skipped when any page has a header-like line) is a recorded decision: plan Risks and Decisions accept the looser rule and the lost signature for a header found only in a table with a later header-like line — non-blocking, follow-up candidate to compute needs_tables from the signature rule
- T026 (RUN-2026-12-21-T026-QA): Findings 3 and 5 are spec-conformant: criterion 5 and the test plan require a repeated no_balance to be refused, and criterion 2 requires the first own-currency amount after the label. Not defects — nothing sent back

## T027 Plan (RUN-2026-12-21-T027-PLAN)

- T027 (RUN-2026-12-21-T027-PLAN): Loopback bind fixed in docker-compose.yml with no new bind variable — editing the mapping makes exposure a deliberate, visible act
- T027 (RUN-2026-12-21-T027-PLAN): Add pyyaml and types-pyyaml as dev dependencies for the static tests — PyYAML is only a transitive runtime dep today and strict mypy needs stubs
- T027 (RUN-2026-12-21-T027-PLAN): Pin the multi-arch index digest on both FROM lines, with an update comment — builds on amd64 CI and arm64 dev machines
- T027 (RUN-2026-12-21-T027-PLAN): Vendored-JS test asserts build inputs and the in-image asset check rather than un-ignoring static/vendor — the JS is generated inside the builder stage, so ignoring host copies is correct
- T027 (RUN-2026-12-21-T027-PLAN): README upgrade uses git pull and docker compose up -d --build, online backup uses Python sqlite3 backup via compose exec — matches build: . and the image has no sqlite3 CLI

## T027 Build (RUN-2026-12-21-T027-BUILD)

- T027 (RUN-2026-12-21-T027-BUILD): Digest pin deferred — the sandbox cannot reach the registry and a digest must not be guessed. Build does every other slice, leaves the FROM lines on their tags with a comment on how to pin, and omits the digest-pin test. Logged as a follow-up.

## T027 QA (RUN-2026-12-21-T027-QA)

- T027 (RUN-2026-12-21-T027-QA): Criterion 6 digest pin not met: treated as a spec question, non-blocking. Build deferred it by recorded decision because the registry was unreachable and a digest must not be guessed; the tag-only FROM lines and update comment stay, and a follow-up pins both lines and adds the digest test. CI-on-main check also unverified (gh denied); Ship relies on the PR docker job.

## Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM2)

- Milestone Review (RUN-2026-12-21-PROJECT-REVIEWM2): M3 planned as 7 tasks (T028 to T034) in epics E9 and E10 — Feature 10 splits into bump script, workflow, version display and image/README; M2 and T027 follow-ups worth clearing before a public release became three hardening tasks; PRD-call follow-ups dropped and listed as questions

## T028 Plan (RUN-2026-12-21-T028-PLAN)

- T028 (RUN-2026-12-21-T028-PLAN): Reject leading zeros and non-ASCII digits in versions — keeps output canonical per semver
- T028 (RUN-2026-12-21-T028-PLAN): Edit pyproject by line and verify the result with tomllib before writing — preserves every other byte yet catches a misread, stdlib only
- T028 (RUN-2026-12-21-T028-PLAN): Read and write with newline empty string to preserve CRLF — every other byte must be unchanged
- T028 (RUN-2026-12-21-T028-PLAN): Bad part exits 2 via argparse, runtime errors exit 1 — follows the CLI exit-code convention
- T028 (RUN-2026-12-21-T028-PLAN): Add scripts/__init__.py only if import scripts.bump_version fails under pytest or mypy — namespace package should work with repo root on sys.path

## T028 QA (RUN-2026-12-21-T028-QA)

- T028 (RUN-2026-12-21-T028-QA): Leave the unused PENDING_BUMP constant in tests/acceptance/test_f10_releases.py — AGENTS.md says the delivering task only deletes the decorator and never edits the frozen acceptance module otherwise; ruff passes, so the unused constant is harmless

## T029 Plan (RUN-2026-12-21-T029-PLAN)

- T029 (RUN-2026-12-21-T029-PLAN): Commit and tag pushed with one git push --atomic origin HEAD:main vX.Y.Z — no orphan tag if the branch push is rejected, and the literal git push the acceptance tests look for stays in the file
- T029 (RUN-2026-12-21-T029-PLAN): bump input passed via env BUMP and used as quoted shell variable; concurrency group does not cancel in-progress runs; release job checks out main with full history; no new dependency since pyyaml is already a locked dev dependency — avoids script injection, avoids a tag without an image, and generate-notes needs tag history

## T029 QA (RUN-2026-12-21-T029-QA)

- T029 (RUN-2026-12-21-T029-QA): Pass all 7 code-review findings to QA as carry-forwards; QA to confirm or reject each — correctness pass is advisory, it can't see the plan
- T029 (RUN-2026-12-21-T029-QA): Workflow-level permissions and major-tag action pins stay as planned; job-level permissions and SHA pins are not required — the acceptance criteria require top-level permissions to be exactly contents: write and packages: write, and require major-version tags, and a unit test enforces both.
- T029 (RUN-2026-12-21-T029-QA): Tag and commit are pushed before the image build, as the plan and criteria require; a partial failure after the push is handled by the RELEASING.md rollback — the ordering is deliberate and not a defect, but the rollback text should also mention reverting the bump commit (follow-up).

## T030 Plan (RUN-2026-12-21-T030-PLAN)

- T030 (RUN-2026-12-21-T030-PLAN): Keep auth pages' version line and leave get_version/templating unchanged unless a test fails — login mockup shows the version under the card and the version is read once at import
- T030 (RUN-2026-12-21-T030-PLAN): Add tests/integration/test_upgrade.py with a local Alembic helper migrating to 0004 before app start — AT-081 only restarts at head, and no src change is needed for a test helper

## T031 Plan (RUN-2026-12-21-T031-PLAN)

- T031 (RUN-2026-12-21-T031-PLAN): Write the .dockerignore matcher as a shared test helper tests/support/dockerignore.py with its own unit tests — pathspec is not a project dependency, and the task allows it only if it already is
- T031 (RUN-2026-12-21-T031-PLAN): Change root-only .dockerignore entries (*.db, __pycache__, cache folders) to **/ forms — under Docker's real rules, which the new matcher follows, they match only at the context root
- T031 (RUN-2026-12-21-T031-PLAN): README cold backup uses docker compose run --rm -T app tar czf - -C /data . to a host file instead of docker run -v spend-tracker-data:/data busybox — Compose prefixes named volumes with the project name, so the old command read the wrong empty volume; streaming to stdout avoids bind-mount permission issues for the non-root user
- T031 (RUN-2026-12-21-T031-PLAN): Rename README Upgrade section to Upgrading and keep git pull plus up -d --build next to pull and up -d — the task names the section, and compose keeps both image and build per ADR-007
- T031 (RUN-2026-12-21-T031-PLAN): README/compose test checks fenced code blocks only: services named by exec, run and cp, a subcommand allowlist, and that the Configuration-table variables equal the compose variables — these are the parts that drift; prose is not parsed
- T031 (RUN-2026-12-21-T031-PLAN): Add a test that the compose image repository equals the release.yml build-push tags, which must be one version tag plus latest — makes matches what T029 publishes structural, not a string check
- T031 (RUN-2026-12-21-T031-PLAN): Build tries the Docker Hub registry API anonymously for the python:3.12-slim index digest; on failure it keeps the T027 fallback and notes it — the sandbox has no Docker CLI
- T031 (RUN-2026-12-21-T031-PLAN): Leave the ghcr.io/astral-sh/uv COPY source on its version tag, not a digest — the task scopes digest pinning to the two FROM lines
- T031 (RUN-2026-12-21-T031-PLAN): Add one CHANGELOG Unreleased bullet for the upgrade and backup instructions — ADR-007 keeps a Keep a Changelog file and prior tasks recorded user-visible changes there
- T031 (RUN-2026-12-21-T031-PLAN): Online backup writes its SQLite copy to the container temp folder (tmp, outside the data volume), copies it out with docker compose cp, then deletes it — that folder is not in the data volume and the app user can write to it

## T031 Build (RUN-2026-12-21-T031-BUILD)

- T031 (RUN-2026-12-21-T031-BUILD): Kept the Dockerfile base image tag-only, no digest pin — the anonymous Docker Hub registry request (curl) was denied by the session, so the digest could not be fetched; the T027 fallback and its comment test stay

## T031 QA (RUN-2026-12-21-T031-QA)

- T031 (RUN-2026-12-21-T031-QA): Keep the root-only .env, .env.* and !.env.example entries in .dockerignore for T031; making them recursive is a candidate follow-up, not a reason to send work back — the plan deliberately left these lines alone, the builder stage only copies frontend into a discarded stage, nothing nested reaches the runtime image, and this behaviour predates the task

## T032 Plan (RUN-2026-12-21-T032-PLAN)

- T032 (RUN-2026-12-21-T032-PLAN): Leave tests/acceptance and tests/unit/test_starter_rules.py unchanged and report them — acceptance inputs are frozen, PRD examples use those names, and the starter file is a pending human ruling
- T032 (RUN-2026-12-21-T032-PLAN): Missing-denylist warning only when CI is set, to stderr, never failing — task asks for a warning, local runs stay quiet; maintainer step documented in RELEASING.md

## T032 Build (RUN-2026-12-21-T032-BUILD)

- T032 (RUN-2026-12-21-T032-BUILD): Starter-dependent tests take the rule from the shipped data through tests/support/starter.py instead of quoting a brand — services read the shipped starter file with no injection point, so a fictional name cannot exercise them, and the plan's other two options (synthetic rule, teach first) do not apply
- T032 (RUN-2026-12-21-T032-BUILD): Left PAYPAL in test_merchant.py unchanged — it is a payment-processor prefix the merchant normaliser strips, so the test needs the real prefix; reported for the human ruling alongside the starter file

## T032 QA (RUN-2026-12-21-T032-QA)

- T032 (RUN-2026-12-21-T032-QA): Accept remaining real names in acceptance tests, test_starter_rules.py, starter_rules.toml and one payment-processor prefix in test_merchant.py as non-blocking spec questions; the human ruling on starter file and PRD examples stays open — frozen or data-tied files cannot be edited by this task, and the processor prefix is the input the merchant normaliser is meant to strip

## T033 Plan (RUN-2026-12-21-T033-PLAN)

- T033 (RUN-2026-12-21-T033-PLAN): Skip an unknown flag reason instead of showing generic text — a code we cannot word has no honest chip, and the card stays reviewable via its other reasons
- T033 (RUN-2026-12-21-T033-PLAN): Detect stale sibling review cards by snapshotting the page before a save and diffing after, then delete or refresh them out of band — covers keyword rules that move other merchants too
- T033 (RUN-2026-12-21-T033-PLAN): Blank the review pager out of band in the reload and empty states and point Reload at the current page — range text and links are wrong once cards have left
- T033 (RUN-2026-12-21-T033-PLAN): Delete a transaction's flags in _apply_type_change when it becomes a repayment — the one place that already handles type-change consequences for edit and revert
- T033 (RUN-2026-12-21-T033-PLAN): Keep text-[10px] on the Review badge with an explanatory comment — no token is below 12px and 12px overflows the 16px badge
- T033 (RUN-2026-12-21-T033-PLAN): Delete in_fee_category rather than use it, derive the history note from INSIGHTS_MIN_MONTHS in the domain, and label savings with the 12 months to the selected month as caption text only — no amounts or test ids change
- T033 (RUN-2026-12-21-T033-PLAN): Treat the fees key (fees) as already stable and add a dismiss round-trip regression test instead of new code — dismissal already works end to end
- T033 (RUN-2026-12-21-T033-PLAN): Fix the headline double count by leaving a price-rise recommendation out of the ranked list when its merchant is in a category call-out or new-subscription note (it stays on the Price rises card) — the call-out already counts the full annual cost and total then equals the sum listed
- T033 (RUN-2026-12-21-T033-PLAN): Define a one-off spike as a larger same-month charge outside the tolerance band, or a higher charge the selected month has fallen back from — integer-testable and leaves the PRD Netflix example unchanged

## T033 Build (RUN-2026-12-21-T033-BUILD)

- T033 (RUN-2026-12-21-T033-BUILD): Dismiss judges non-subscription entries with the subscription dismissals applied — a price rise is listed only when its subscription is not covered, so dismissing a covered subscription must let its rise be dismissed too
- T033 (RUN-2026-12-21-T033-BUILD): I4 fees key needed no code change — existing dismiss and undo route tests already cover the fees round trip; added a service-level and domain pin of key fees

## T033 QA (RUN-2026-12-21-T033-QA)

- T033 (RUN-2026-12-21-T033-QA): Finding 1/2 (monthly_charges picks the smallest charge when the largest is out of band; a same-month rise is hidden until next month) is the behaviour plan S2 specifies and Risks accepts, so it is a spec question and not a defect; no change this task. A merchant billed a small side charge beside the subscription would show the side charge as the month's charge; a candidate follow-up can pick the charge nearest the run's amount instead — the plan's rule and its test were followed as written

## T034 Plan (RUN-2026-12-21-T034-PLAN)

- T034 (RUN-2026-12-21-T034-PLAN): Over-long login password counts as a failed attempt and raises the same PasswordTooLongError message as the forms — task asks for the same message; recording the attempt keeps lockout accounting uniform
- T034 (RUN-2026-12-21-T034-PLAN): Stale or forged category id in the bulk budget save gives a form-level message and a 400 with nothing saved, ids parsed in the route (ASCII digits, max 18) — matches the all-or-nothing save and keeps int() off untrusted strings
- T034 (RUN-2026-12-21-T034-PLAN): Double submit fixed with hx-sync this:drop on the budget form plus an id on the input for focus restore — one attribute each, keeps the no-JS Enter path
- T034 (RUN-2026-12-21-T034-PLAN): Suggest form kept across dismiss and undo by a hidden suggest field and hx-preserve on the form; fall back to open-form-only if hx-preserve misbehaves — smallest change, no new routes

## T034 Build (RUN-2026-12-21-T034-BUILD)

- T034 (RUN-2026-12-21-T034-BUILD): Kept hx-sync this:drop on the budget cell though one Enter already sends one request in Chromium — the change and submit triggers both fire, but htmx drops the queued second request once the first swap replaces the form; hx-sync makes that explicit instead of relying on it. hx-preserve on the suggest form and htmx's id-based focus restoration both work as planned, so no app.js fallback was added.
- T034 (RUN-2026-12-21-T034-BUILD): A bad category id with an amount in the bulk save sends a never-existing id (-1) to the service along with the real rows — the service then validates every real row, reports their errors, and saves nothing, with no change to its contract; the route hides the unknown-id error and shows the form-level message instead.

## T034 QA (RUN-2026-12-21-T034-QA)

- T034 (RUN-2026-12-21-T034-QA): Finding 1 (hx-sync drop loses a second edit during an in-flight save) is non-blocking, left as built — the plan's Risks accepts it, the swap shows the server value again so it is visible rather than silent, and hx-sync replace would send two POSTs per Enter and break criterion 1

## Change Intake (RUN-2026-12-22-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Increment 2 supersedes no acceptance tests; AT-060 stays unedited although its three bakery rows become a group card, so the design or the test driver must handle groups — the PRD says AT-054 to AT-060 pass unedited
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Group Undo returns every transaction in the group even where the couldn't-categorise flag was cleared; single-card Undo is unchanged — the PRD states group Undo explicitly and does not change the single card
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): A category chosen on a group card applies to every listed transaction, including hand-categorised ones; differing notes are kept when the note field is blank — an explicit group choice is a hand choice, and existing notes should not be wiped silently
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Increment 3 supersedes no acceptance test — the PRD changes only the default port and the private-repository notes, and says no acceptance test needs new assertions
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Remove or invert the docker login assertion in test_readme_upgrading_covers_published_and_local_images — the PRD explicitly removes that note, although it says the README checks change only for the port; it is a unit test, not an acceptance test
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Keep CI's two jobs, validate and docker, and add the installer checks as steps inside them — an existing unit test fixes the job names and the PRD does not say that changes
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Any author or source field in the Proxmox scripts holds only robearlam/spend-tracker — the project allows no other identifying string, and the PRD does not change that rule
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Increment 4 supersedes no acceptance test — the PRD adds Hide beside existing controls, and with nothing hidden every page shows what it does today
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Categories & Rules transaction and match counts keep counting hidden transactions — the PRD does not say they change, and its change and delete questions count hidden ones
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): The CSV export leaves hidden transactions out but keeps its button label and columns — the PRD states the exclusion and asks for no other change
- Change Intake (RUN-2026-12-22-PROJECT-CINTAKE): Edit, revert, delete and review-save addresses answer 404 for a hidden transaction — the PRD assumes hidden transactions cannot be edited until unhidden, so a stale page must not change one

## Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): ADR-009: group review cards on read by merchant key and page by card in SQL; review_items keeps its signature — no migration or stack change is needed and the backlog is never loaded whole
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Group save and undo use new routes /review/group and /review/group/undo with the member ids in one field; the single-card route and form are unchanged — a save then acts only on what was shown, and one field avoids the form parser's field limit
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): A group save renames its members' uncategorised flags to uncategorised_kept, which the sweep ignores — group Undo can then return every transaction with no migration, while single-card Undo stays as it is
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): The shared test driver reads group rows and submits the group form, with the same return values — AT-060 stays unedited; the change must land with the group card
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Community repository not read before design — the sandbox allows no GitHub host; ADR-010 marks every upstream assumption unverified, raw.githubusercontent.com is added to the stack, and the first installer task must read upstream before writing the scripts, with upstream winning on convention
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Port 7736 and the public repository are an amendment to ADR-007, and the Proxmox installer is new ADR-010 — the application architecture itself does not change
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): The repository-specific override is one block in the ct script that swaps only the install-script URL during build_container and rewrites the update command — it depends least on upstream internals and deleting it readies the pull request
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Container tests substitute the source under test with a curl shim at the network edge and run as a step of the docker CI job — the shipped scripts carry no test hooks and the two CI job names stay as a test requires
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Keep the PRD file names ct/spend-tracker.sh and install/spend-tracker-install.sh even if upstream would derive spendtracker — the published install command is the user-facing contract
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Update rebuilds the program folder at its original path after moving the old tree aside, restoring tree, version file and database from an exit trap — the old virtual environment only works at its original path and errexit must stay on
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): Replaces the earlier entry about reading upstream: no curl permission and no new sandbox domain, because the factory never allows agents to fetch; the maintainer supplies copies of the community files in data/upstream, and the first installer task stops without them
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): ADR-011: hidden state is a boolean column on transaction (revision 0011) with one shared VISIBLE predicate added explicitly to each counted query, proved by an equivalence test against deleted rows — an ORM global filter acts invisibly and misses session.get, and a separate table would split duplicate, rule and import-deletion reads
- Architecture Review (RUN-2026-12-22-PROJECT-ARCHREV): ADR-009 amended: review cards get separate Hide forms posting to /review/hide, with the save forms unchanged — meets the PRD and leaves every earlier acceptance test unedited; no stack change

## Decomposition (RUN-2026-12-22-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-22-PROJECT-DECOMP): Increment 2 is one milestone M4 with two tasks, T035 (group cards, group save, paging, in-place updates) and T036 (group Undo and kept flags) — the change is small, and between the two tasks the group toast has no Undo while main stays green.
- Decomposition (RUN-2026-12-22-PROJECT-DECOMP): The new acceptance tests match the bakery merchant name and rule by how they start (EXAMPLE BAKERY) — the current derivation keeps the suburb (EXAMPLE BAKERY HILLTON), although the PRD example writes EXAMPLE BAKERY, and the PRD puts changing the derivation out of scope.
- Decomposition (RUN-2026-12-22-PROJECT-DECOMP): Increment 3 is one milestone, M5, with three tasks (T037 port and docs, T038 Proxmox install, T039 update and README) — the port change is independent of the installer, which may stop for missing upstream copies, so it goes first; update depends on install
- Decomposition (RUN-2026-12-22-PROJECT-DECOMP): Installer acceptance tests drive a stub container driver (tests/support/installer.py) whose container methods T038 and T039 implement, and Decomposition registers the installer pytest marker and its skip-unless SPEND_TRACKER_INSTALLER_TESTS=1 rule (ADR-010 gave the marker to the first test using it) — how to load the upstream shared functions is unverified, and pending tests need the marker to be collected
- Decomposition (RUN-2026-12-22-PROJECT-DECOMP): Increment 4 is one milestone, M6, of three chained tasks (T040 hidden state, exclusion and drawer Hide; T041 Review Hide and Undo; T042 Show hidden and Unhide) — exclusion lands with the first Hide control, and drawer Hide can reach any transaction, so the not-counted tests need no other screen. No acceptance test is superseded.

## T035 Plan (RUN-2026-12-22-T035-PLAN)

- T035 (RUN-2026-12-22-T035-PLAN): Group form sends note_included=1 only when member notes matched at render time, empty otherwise — a blank note then never wipes notes the user saw as differing
- T035 (RUN-2026-12-22-T035-PLAN): A group save acts on every submitted open id even if a rename has split their merchants; main card, rule merchant and toast name come from the newest acted member — ADR-009 scopes a save by id, and other cards are covered by the page comparison
- T035 (RUN-2026-12-22-T035-PLAN): Group header merchant and pre-filled keyword use the newest member spelling — members can differ in case or spacing only, and one must be shown
- T035 (RUN-2026-12-22-T035-PLAN): Group toast is its own partial and includes the note when all acted members share one — matches the single-card toast and leaves room for the T036 Undo
- T035 (RUN-2026-12-22-T035-PLAN): Group form carries data-swap-errors and the single card is left unchanged — htmx drops 400 answers otherwise, and the task requires the refused group card to re-render while the single markup stays as is
- T035 (RUN-2026-12-22-T035-PLAN): Unparseable parts of transaction_ids are ignored and no usable open id answers 404 — bad input never gives a server error
- T035 (RUN-2026-12-22-T035-PLAN): Group total is green only when negative — green marks money coming back, as on refund amounts

## T035 Build (RUN-2026-12-22-T035-BUILD)

- T035 (RUN-2026-12-22-T035-BUILD): card_changes returns the category choices with the changed cards, so the review route renders every re-rendered card from one service call — the route may not query the database and the plan's CardChanges shape needs categories to render

## T035 QA (RUN-2026-12-22-T035-QA)

- T035 (RUN-2026-12-22-T035-QA): A group save from a stale page may reapply the shared category the page was showing over a member changed elsewhere since, and learn the merchant rule; accepted for T035, not sent back to Build — the plan records this risk, ADR-009 applies a submitted category that differs from any member, and the single card already behaves the same way. PRD 002 wording (Mark reviewed without choosing keeps categories) covers members that differ when the page is shown; comparing with the category shown at render time would be a follow-up

## T036 Plan (RUN-2026-12-22-T036-PLAN)

- T036 (RUN-2026-12-22-T036-PLAN): Keep uncategorised flags (as uncategorised_kept) on every group save that reviews, including Mark reviewed with no category change; note-only saves do not convert — otherwise a later categorising save would sweep an undone member
- T036 (RUN-2026-12-22-T036-PLAN): Group Undo acts on the submitted ids that are still reviewed, 404 only when none are, and the toast carries only the ids the save acted on — mirrors the group save and never un-reviews something reviewed elsewhere beforehand
- T036 (RUN-2026-12-22-T036-PLAN): uncategorised_ids treats an uncategorised_kept flag as already flagged — a repeated flag_batch must not show the same reason twice

## T036 Build (RUN-2026-12-22-T036-BUILD)

- T036 (RUN-2026-12-22-T036-BUILD): Enabling AT-089 also removed the then-unused import pytest from tests/acceptance/test_f05_review_groups.py — lint fails on the unused import; no assertion, input or expected text changed

## T036 QA (RUN-2026-12-22-T036-QA)

- T036 (RUN-2026-12-22-T036-QA): Correctness finding 1 (a group Mark reviewed with no category also keeps the flags of still-uncategorised rows, so import-done stops counting them and after Undo a later category keeps them listed) is accepted, not sent back to Build — ADR-009 converts on every reviewing group save and omits kept flags from the import summary, and task criteria 3 and 5 require both outcomes. Converting only rows that end with a category would let a later sweep remove an undone row. Counting still-uncategorised kept rows on import-done would be a follow-up needing a change to ADR-009 and criterion 5
- T036 (RUN-2026-12-22-T036-QA): Correctness finding 2 (group Undo returns to page 1 of Review, so from a later page the restored cards are out of view and typed input is lost) is accepted for T036 — the task scope says the browser is sent to /review as the single-card Undo does, and PRD 002 only requires the group to be back in the list. Keeping the page on both Undo routes would be a follow-up

## T037 Plan (RUN-2026-12-22-T037-PLAN)

- T037 (RUN-2026-12-22-T037-PLAN): Invert the docker login assertion in test_readme_upgrading_covers_published_and_local_images to assert that docker login is absent from Upgrading, rather than deleting it — it keeps the removal guarded by a unit test
- T037 (RUN-2026-12-22-T037-PLAN): Put the port change line under the existing Unreleased, Changed heading in CHANGELOG.md, naming both ports and the need for the new docker-compose.yml — it is a change to existing behaviour and the file already has that heading
- T037 (RUN-2026-12-22-T037-PLAN): Change the port literals in place with no shared port constant — the Dockerfile, Compose file and docs cannot import one, and cli.py is the only Python use
- T037 (RUN-2026-12-22-T037-PLAN): Add no README note about published images that still listen on 8000 before the next release — the task rules out upgrade instructions and ADR-007 already records the consequence

## T037 QA (RUN-2026-12-22-T037-QA)

- T037 (RUN-2026-12-22-T037-QA): Correctness finding 1 (until a release includes the port change, and whenever SPEND_TRACKER_VERSION pins 0.2.0 or older, the new compose file maps 7736 to an image that listens on 8000) is accepted, not sent back to Build — ADR-007 records the window, PRD 003 says the new image needs the new compose file with no fallback or upgrade instructions, and task criterion 6 allows no other README change. The maintainer should release soon after merge
- T037 (RUN-2026-12-22-T037-QA): Correctness finding 2 (an existing Docker install that only runs docker compose pull keeps the 8000 mapping and becomes unreachable, and the README does not say to update docker-compose.yml) is accepted, not sent back to Build — PRD 003 makes the port the one allowed breaking change, rules out upgrade instructions and asks only for the CHANGELOG line, which is present. The bump level is the maintainer's choice at release time; RELEASING.md defines MAJOR as covering manual upgrade steps

## T038 Plan (RUN-2026-12-22-T038-PLAN-REV3)

- T038 (RUN-2026-12-22-T038-PLAN-REV3): The installer test release server runs on the container loopback, with a curl shim pointing at it — no host networking is needed and only requests naming robearlam/spend-tracker are redirected
- T038 (RUN-2026-12-22-T038-PLAN-REV3): Extra container checks (crash restart, settings file permissions, update entrypoint) go in a new test file — the written acceptance tests are not edited
- T038 (RUN-2026-12-22-T038-PLAN-REV3): Until T039, update_script says updating is not available and changes nothing — the ct template needs the function but rollback belongs to T039
- T038 (RUN-2026-12-22-T038-PLAN-REV3): Use upstream's existing babybuddy ct and install scripts as the reference in place of the annotated templates, which are not in the supplied copies — upstream's CONTRIBUTING.md puts the templates on its website and tells contributors to use existing scripts as reference; nothing is written from memory or fetched. This is the orchestrator's call, not the maintainer's approval; the maintainer should compare the scripts with the website templates before submitting upstream. Build amends ADR-010 to say so
- T038 (RUN-2026-12-22-T038-PLAN-REV3): Load the shared functions from community-scripts/core (core/build.func, lxc/install.func) with upstream's bootstrap — upstream has moved them there from misc/
- T038 (RUN-2026-12-22-T038-PLAN-REV3): The ct script sets NSAPP and var_install to the spend-tracker names — upstream would derive spendtracker, and the hostname, file names and update name must agree
- T038 (RUN-2026-12-22-T038-PLAN-REV3): Redirect with upstream's COMMUNITY_SCRIPTS_URL setting instead of a curl function, set after loading, printing upstream's unofficial-source notice without a confirmation question — ADR-010 prefers a provided setting, it also covers the container's update command, and the PRD allows no extra questions
- T038 (RUN-2026-12-22-T038-PLAN-REV3): T039 must save and restore the release helper's pending marker file as well as its version file — upstream's release helper uses both

## T038 Build (RUN-2026-12-22-T038-BUILD-REV3)

- T038 (RUN-2026-12-22-T038-BUILD-REV3): Container tests written but not run by Build: Docker is unavailable in the sandbox, so AT-096 to AT-100 and the service test are unverified until CI runs them — they are enabled as the plan requires and must not be read as passing
- T038 (RUN-2026-12-22-T038-BUILD-REV3): The installer test driver starts the container with stop signal SIGRTMIN+3 and publishes only the download-fails fault; the build-fails and start-fails releases are left to T039 — systemd ignores SIGTERM as a shutdown request, and those faults are only used by the update tests

## T038 QA (RUN-2026-12-22-T038-QA-REV3)

- T038 (RUN-2026-12-22-T038-QA-REV3): Correctness finding 3 (a COMMUNITY_SCRIPTS_URL set by the user is replaced with the main branch of this repository) is accepted, not sent back to Build — the plan and the ADR-010 amendment specify that the override always sets this address, so the update command in the container uses it too; a fork or branch can still be tested by running the ct script from a checkout, because upstream prefers local ct and install folders over the address

## T039 Plan (RUN-2026-12-22-T039-PLAN)

- T039 (RUN-2026-12-22-T039-PLAN): The restore trap is armed on EXIT only and chains upstream on_exit; upstream INT and TERM handlers end in exit, so they reach it — keeps upstream's messages and covers all three signals ADR-010 names
- T039 (RUN-2026-12-22-T039-PLAN): The database backup is spend-tracker.db.backup with matching -wal, -shm and -journal names, and the saved version file and pending marker are .spend-tracker.backup and .spend-tracker.pending.backup in root's home — ADR-010 names no paths, and SQLite can open a backup set named this way
- T039 (RUN-2026-12-22-T039-PLAN): The test driver's update method puts a df shim in the test container that reports low usage for / — the container shares the CI runner's disk, and above 80 percent the shared storage check would abort an unattended update for reasons unrelated to the scripts
- T039 (RUN-2026-12-22-T039-PLAN): Broken releases are archive edits made by the test driver: build-fails replaces scripts/build_assets.py with a failing one; start-fails adds an Alembic revision creating installer_probe and raises after upgrade_head in app.py — shipped code carries no test hooks
- T039 (RUN-2026-12-22-T039-PLAN): The README section Run on Proxmox goes immediately before Run with Docker — that keeps the two side by side without splitting the Docker-only sections that follow it
- T039 (RUN-2026-12-22-T039-PLAN): The restore puts back database and version files only when the moved-aside previous program folder exists, and moves the program tree back last — the backup is always complete by then, and an interrupted restore is repeated by the next update
- T039 (RUN-2026-12-22-T039-PLAN): Update replaces only the program tree; the service unit, the spend-tracker command wrapper and the settings file stay as installed — ADR-010 update steps do not rewrite them

## T039 Build (RUN-2026-12-22-T039-BUILD)

- T039 (RUN-2026-12-22-T039-BUILD): Removed the unused pytest import from the Proxmox README acceptance module along with its skip decorators and PENDING constant — ruff fails lint on the import; no assertion, input or expected text changed

## T039 QA (RUN-2026-12-22-T039-QA)

- T039 (RUN-2026-12-22-T039-QA): Correctness finding 1 (an update cut off by power loss or a kill can leave the new version running, and the next update then restores the older database) is accepted, not sent back to Build — ADR-010 step 2 requires an interrupted update to be restored first and the plan lists this under Risks; keeping a copy of the live database before the restore is suggested as a follow-up
- T039 (RUN-2026-12-22-T039-QA): Correctness finding 2 (an interruption or error during the service stop leaves the app stopped with no restore) is accepted, not sent back to Build — the task, the plan and ADR-010 all say the restore trap is armed after the service stops, and nothing has been changed at that point so no data is at risk; arming it before the stop is suggested as a follow-up

## T040 Plan (RUN-2026-12-23-T040-PLAN)

- T040 (RUN-2026-12-23-T040-PLAN): The drawer's Hide is its own form placed after the edit form (no nested forms); the footer button joins it with the form attribute — it posts only csrf_token and next, so unsaved typing is discarded, and it needs no JavaScript
- T040 (RUN-2026-12-23-T040-PLAN): Hide is a plain form post with no HTMX attributes, answered 303 to next — the same behaviour as the Delete question, which is where the task says Hide returns
- T040 (RUN-2026-12-23-T040-PLAN): Footer order is Delete, Hide on the left and Cancel, Save on the right; Hide uses the neutral secondary style, with tighter padding and gap on phones — Hide is reversible so it is not styled as destructive, and four buttons must fit 390 px
- T040 (RUN-2026-12-23-T040-PLAN): flagged_pairs, flags_for and the other flag-table statements stay unchanged — ADR-011 lists neither; they only avoid duplicate flags or read flags of ids already chosen by a visible query

## T040 Build (RUN-2026-12-23-T040-BUILD)

- T040 (RUN-2026-12-23-T040-BUILD): Removed the now-unused pytest import from tests/acceptance/test_f06_hidden_not_counted.py along with its ten skip decorators — all of the file's tests are T040's, so lint fails on the import; no assertion, input or expected text changed

## T040 QA (RUN-2026-12-23-T040-QA)

- T040 (RUN-2026-12-23-T040-QA): Correctness finding 2 (with its flagged rows hidden, an import's done page says Nothing unusual and that every payment was recognised) is accepted, not sent back to Build — ADR-011 lists batch_code_counts and batch_flagged_total as visible only and requires hidden rows to read like deleted ones, which give the same card today; softer wording is suggested as a follow-up

## T041 Plan (RUN-2026-12-23-T041-PLAN)

- T041 (RUN-2026-12-23-T041-PLAN): Hide and Hide all are secondary outline buttons in their own right-aligned row under the card's save form (full width on phones), and each group row's Hide is a small outline button by its amount with an aria-label naming the description and amount — no mockup shows them, the save form stays first and unchanged, and row buttons stay distinguishable to screen readers
- T041 (RUN-2026-12-23-T041-PLAN): The Hide toast's wording follows the number of rows actually hidden (one: description and signed amount; more: merchant, count and signed total), and Undo carries exactly those ids — the route cannot tell Hide from Hide all by its fields, and a stale Hide all must not claim or unhide rows it did not hide
- T041 (RUN-2026-12-23-T041-PLAN): The hide update returns the rows it changed (UPDATE with RETURNING) and services/hidden.py builds the toast data from them — no new read of transaction is needed and the reported ids cannot differ from the hidden ones
- T041 (RUN-2026-12-23-T041-PLAN): After a row is hidden, its own group card is re-rendered from stored values, so anything typed but unsaved on that one card is lost; other cards are untouched — the card's members changed, and preserving its inputs would need new client script
- T041 (RUN-2026-12-23-T041-PLAN): Enabling AT-119 to AT-123 also removes the then-unused pytest import from the acceptance module, as T040's module has none — lint would fail otherwise; no assertion or input changes

## T041 Build (RUN-2026-12-23-T041-BUILD)

- T041 (RUN-2026-12-23-T041-BUILD): On a group card the row Hide forms precede the save form in the markup — the plan puts them inside each row, which is above the save form, so 'save form first' holds only on a single card; no test or driver depends on form order, and reordering with CSS would break tab order

## T041 QA (RUN-2026-12-23-T041-QA)

- T041 (RUN-2026-12-23-T041-QA): Correctness finding 3 (Undo after hiding on a later page returns to page 1) stays as built — criterion 6 and the plan require the redirect to /review, matching the other Review Undo actions; returning to the same page is at most a later improvement

## T042 Plan (RUN-2026-12-23-T042-PLAN)

- T042 (RUN-2026-12-23-T042-PLAN): The Show hidden link sits beside the Transactions page title, outside every list state — one place that is present with data, with filters matching nothing and with everything hidden, without changing the filter row
- T042 (RUN-2026-12-23-T042-PLAN): The Unhide form also sends the page number and the redirect returns to that page of the hidden view, clamped to the last page — keeps the user's place; no existing form or route changes
- T042 (RUN-2026-12-23-T042-PLAN): Phone cards in the hidden view show each row's full date and have no day headings — rows span several months and years, and the list's day heading omits the year
- T042 (RUN-2026-12-23-T042-PLAN): A hidden repayment shows a dash as its category, with the Repayment tag and an unsigned amount; refunds keep the minus sign and Refund tag; no note, Edited marker or edit control is shown — matches the list, and the PRD names only date, description, category and amount

## T042 Build (RUN-2026-12-23-T042-BUILD)

- T042 (RUN-2026-12-23-T042-BUILD): Added the two blank lines ruff format requires to the Python snippet in factory/work/T042/plan.md (whitespace only, no change to the plan's content) — lint checks Python blocks in Markdown and failed on it

## Change Intake (RUN-2026-12-24-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-24-PROJECT-CINTAKE): Increment 5 supersedes no acceptance test — the PRD changes five existing behaviours but none is asserted by an active test, and it says all must pass unedited
- Change Intake (RUN-2026-12-24-PROJECT-CINTAKE): On Review, never skipping or repeating a card takes priority over the plain page-offset link: /review?page=N keeps its meaning and the scroll link may carry an extra position marker — an offset shifts once cards are reviewed, hidden or deleted
- Change Intake (RUN-2026-12-24-PROJECT-CINTAKE): Menu links keep carrying the chosen month, which opens the Month view, and existing empty-list and reload messages are kept where they still apply — the PRD does not say these change

## Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Review list loads by position cursor after=date.id on /review?page=N, with repeats dropped by card key in app.js; saves compare every open card (ADR-012) — offset pages would skip cards after a removal
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Review delete is two CSRF POSTs, ask then delete, reusing the hide card-change flow (ADR-012) — keeps large groups out of addresses and works without JavaScript
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Timeframes add week, year and from/to parameters beside month, with list_transactions gaining keyword-only arguments (ADR-013) — existing addresses and tests keep their meaning
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Bulk changes post the ticked ids or the shown dates and filters, and do nothing if anything is stale or the matching count differs; new bulk routes, category by chunked update with no rule (ADR-013) — a delete must never cover rows the question did not count
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Favicon files are committed under web/static/icons, made by a hand-run script using the existing Playwright browser (ADR-005 amendment) — no new dependency or build step; the SVG holds literal accent colours

## Decomposition (RUN-2026-12-24-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): Increment 5 is one milestone M7 with six tasks (T043 to T048): continuous list before Review delete, timeframes before bulk changes, both deletes together after the selection — the change is small enough to ship as one usable increment and this order puts the uncertain work first
- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): Test ids and markup the driver reads are fixed in tasks T044 to T047 (row-select on the checkbox input, Cancel as a link in every delete question, hidden inputs in bulk-form and in both delete confirm forms) — ADR-012 and ADR-013 leave these open and acceptance tests need one contract

## T048 Plan (RUN-2026-12-24-T048-PLAN)

- T048 (RUN-2026-12-24-T048-PLAN): apple-touch-icon.png is rendered full-bleed (accent square with no transparent rounded corners) while favicon.svg and favicon.ico keep the rounded square — iOS paints transparency black and applies its own rounding, so the home-screen icon still shows the rounded accent mark
- T048 (RUN-2026-12-24-T048-PLAN): favicon.svg uses a 32 unit square with corner radius 7 and the sidebar brand path unchanged (stroke 2.4) centred at 24 units, a larger share of the square than in the sidebar — the symbol stays legible at 16x16
- T048 (RUN-2026-12-24-T048-PLAN): The icons-are-packaged check is test -f lines in the Dockerfile run against the installed package, plus offline unit tests of those lines, .dockerignore and the wheel target; no wheel is built inside pytest — hatchling is not installed in the dev environment and building would need the network. Proxmox install needs no change because it installs the same package from the release tarball
- T048 (RUN-2026-12-24-T048-PLAN): The chart's screen reader table loses its caption entirely and is named only by the Spend over time heading, so the month the 12 months end at is no longer announced as a title — the task requires the caption gone and the month row headers still give the range

## T045 Plan (RUN-2026-12-24-T045-PLAN)

- T045 (RUN-2026-12-24-T045-PLAN): list_transactions also takes keyword-only shown_from and shown_to — the fallback for a refused custom range belongs in the service, not the route
- T045 (RUN-2026-12-24-T045-PLAN): An unusable week or year value shows the latest one with data, and years above 9998 count as unusable — matches the month fallback and avoids date overflow
- T045 (RUN-2026-12-24-T045-PLAN): A bad custom range with no usable shown range gives the plain latest-month view with no error — the month view has no range inputs and only a hand-typed address gets there
- T045 (RUN-2026-12-24-T045-PLAN): A refused custom range answers 200, not 400 — it is a GET page that still lists rows, and the test driver expects 200
- T045 (RUN-2026-12-24-T045-PLAN): The filter form's timeframe parameters sit outside it, linked by the form attribute — only the range form then holds from and to
- T045 (RUN-2026-12-24-T045-PLAN): The edit next value is the canonical address of the listed page, not the raw request URL — it always carries the timeframe and drops refused values
- T045 (RUN-2026-12-24-T045-PLAN): The range button reads Show and custom range has no month-label — Apply is taken by the T046 bulk bar and the date inputs already show the range

## T045 QA (RUN-2026-12-24-T045-QA)

- T045 (RUN-2026-12-24-T045-QA): A custom range with a day in year 9999 (To 9999-12-31) keeps the shown range with no message, as designed — the plan records that years above 9998 count as unusable and that an unusable date lists the shown range without a message (avoids date overflow); not a defect for T045

## T046 Plan (RUN-2026-12-24-T046-PLAN)

- T046 (RUN-2026-12-24-T046-PLAN): A refused bulk change says: Nothing was changed. The list may have changed since you selected those rows. Select them again. — no document gives the wording and one message covers every refusal
- T046 (RUN-2026-12-24-T046-PLAN): The posted total is compared only when all_matching is set; ticked ids are refused only for an unknown or hidden id or unusable posted values — the ids already say exactly which rows are covered
- T046 (RUN-2026-12-24-T046-PLAN): The result message uses 1 transaction or N transactions, adds N repayment(s) skipped only when above 0, and reads 0 transactions moved when only repayments were ticked — follows the PRD example and stays truthful
- T046 (RUN-2026-12-24-T046-PLAN): The bulk form's own action is /transactions/bulk-category and Apply is its first submit button — pressing Enter would otherwise post to /transactions, which has no POST route
- T046 (RUN-2026-12-24-T046-PLAN): Without JavaScript the header checkbox, count, Select all matching and Clear stay hidden; app.js reveals them — they cannot work without it
- T046 (RUN-2026-12-24-T046-PLAN): One header checkbox serves desktop and phone: the table head shows on phones with only that cell and a visible Select all label — two elements would share the select-all test id
- T046 (RUN-2026-12-24-T046-PLAN): The bulk bar's picker is the category_select macro labelled New category, with the disabled Choose a category placeholder — keeps the colour dot and stays distinct from the Category filter

## T046 Build (RUN-2026-12-24-T046-BUILD)

- T046 (RUN-2026-12-24-T046-BUILD): The bulk message keeps the ADR-013 name to for the category id: the redirect appends it last, and the list reads the last to as the category when bulk=moved and any earlier one as the custom range end — from and to already name a custom range, so a single scalar parameter would have broken the landing page's timeframe

## T046 QA (RUN-2026-12-24-T046-QA)

- T046 (RUN-2026-12-24-T046-QA): Apply with no category, or Enter on a row box with none chosen, changes nothing and shows no message, as planned; the lost ticks are a usability follow-up that can be fixed in the browser (require the choice) without changing that server behaviour — ADR-013 says nothing changes and the plan says no message
- T046 (RUN-2026-12-24-T046-QA): The bulk message staying in the address, so it shows again on reload, is accepted for T046 — ADR-013 words the message from parameters added to next; nothing is changed twice

## T043 Plan (RUN-2026-12-24-T043-PLAN)

- T043 (RUN-2026-12-24-T043-PLAN): Review next load is triggered by a near-end event from an IntersectionObserver in app.js with a 600px bottom margin (hx-trigger is near-end, click) — htmx 2.0.11 rejects rootMargin as a syntax error, so the ADR-012 trigger string cannot work
- T043 (RUN-2026-12-24-T043-PLAN): app.js drops out-of-band card swaps whose target is not on screen before htmx swaps them — htmx otherwise logs htmx:oobErrorNoTarget with console.error
- T043 (RUN-2026-12-24-T043-PLAN): A Review load times out after 30 seconds and shows the failure state — htmx has no default timeout and ADR-012 names timeouts
- T043 (RUN-2026-12-24-T043-PLAN): Loading wording is Load more payments for the link and Loading more payments… for the spinner — neither the PRD nor the design gives it
- T043 (RUN-2026-12-24-T043-PLAN): The reload note keeps its wording, sits outside the review list and links to /review — a continuous list is only sensibly reloaded from the top
- T043 (RUN-2026-12-24-T043-PLAN): Integration tests that expect the server reload note or the pager on Review are updated — the PRD names those files and ADR-012 removes the behaviour

## T044 Plan (RUN-2026-12-24-T044-PLAN)

- T044 (RUN-2026-12-24-T044-PLAN): On Review cards and group rows the Delete form comes just before the Hide form, in the page and on screen — the existing Hide integration test requires the Hide form to stay last and the task requires earlier review tests to pass unedited
- T044 (RUN-2026-12-24-T044-PLAN): The question for several transactions has the title Delete all N transactions from the merchant and adds the line This can't be undone. Importing their statements again brings them back. — the PRD gives only the question and both delete dialogs should warn that it is permanent
- T044 (RUN-2026-12-24-T044-PLAN): The delete dialog also closes when the answer is 404 — otherwise the existing no-longer-exists toast would sit behind the modal backdrop

## T047 Plan (RUN-2026-12-24-T047-PLAN)

- T047 (RUN-2026-12-24-T047-PLAN): The question and the result message use the singular for one: Delete 1 transaction? ... Importing its statement again brings it back, and 1 transaction deleted. Otherwise N transactions deleted. — the documents word only the plural question and ask only that the message gives the number
- T047 (RUN-2026-12-24-T047-PLAN): The bulk question carries the posted selection on unchanged, including the total from the list, and leaves out the ticked ids when all matching is set — recounting the total at the question would hide a change made since the list was shown, and the ids are not read in that case
- T047 (RUN-2026-12-24-T047-PLAN): A stale selection is refused already at the question, with the existing Nothing was changed message on the list; an empty one goes back to the list with no message — same outcomes as Apply, and a count that cannot be honoured should not be shown
- T047 (RUN-2026-12-24-T047-PLAN): All matching is guarded by the count only, as ADR-013 says, with no fingerprint of the rows — one row leaving and another arriving between the list and the confirmation would pass, which needs a second tab in a single-user app; recorded as a risk
- T047 (RUN-2026-12-24-T047-PLAN): In the dialog the bulk Delete form posts with HTMX, disables its button while sending and is answered with HX-Redirect; on the plain page it is an ordinary form answered 303 — a double click would otherwise send a second request and end on Nothing was changed after a successful delete
- T047 (RUN-2026-12-24-T047-PLAN): On phones the row delete button sits in the card's second line under the amount, left of the edit chevron; on desktop it is its own column after the pencil — beside the chevron on one line, two 44 px targets would squeeze the description
- T047 (RUN-2026-12-24-T047-PLAN): The row delete button is labelled Delete followed by the description, and a row delete shows no message — labels stay distinguishable to screen readers, and the task leaves the existing delete route unchanged
- T047 (RUN-2026-12-24-T047-PLAN): The bulk=deleted&n=1 case of test_unusable_message_parameters_are_ignored in test_bulk_routes.py is replaced by unusable deleted addresses — ADR-013 names bulk=deleted as a valid message and this task delivers it; it is an integration test, not an acceptance test

## T047 QA (RUN-2026-12-24-T047-QA)

- T047 (RUN-2026-12-24-T047-QA): Deleting every row of the newest or oldest week, month or year keeps the existing fallback to a period with data, with the message still shown — ADR-013 and the plan accept it, although it reads against the same-timeframe criterion; keeping the emptied period shown is left as a follow-up
- T047 (RUN-2026-12-24-T047-QA): Delete all matching stays guarded by the count only, so a row swapped for another between the list and the confirmation would be deleted — ADR-013 fixes the count check, although the criterion says a delete never covers other rows than were counted; it needs a second tab or an import in between
- T047 (RUN-2026-12-24-T047-QA): The bulk question for one transaction keeps the plural second line, Importing their statements again brings them back, as built — the PRD, ADR-013 and the plan criterion give that line literally, and this supersedes the singular second line written in the Plan stage decision

## Change Intake (RUN-2026-12-28-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Increment 6 may supersede only AT-157 — the PRD moves Spend over time to Reporting, and it is the only acceptance test that reads that chart on the Dashboard; the Feature 7 and navigation changes only add.
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): The months, merchants and Reporting link are added only to the recommendation on the Insights page, not to the Dashboard top three or the Above your usual card — the PRD changes Insights and says the rest of the Dashboard is unchanged.
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Reporting says No earlier data to compare only when the previous timeframe ends before the first transaction, otherwise it compares even against zero with no percentage — this matches the PRD's Year and custom range examples.
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Increment 7: AT-178 is listed under Behaviour Changes with AT-177 — it looks the panel up by the text What changed, which the PRD renames; only the heading text changes, its behaviour is kept
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Increment 7: nothing to compare for the regular spending panel is judged on all merchants, before the regular filter — keeps the existing hide rule, so a timeframe where only one-off merchants changed shows No changes in your regular spending

## Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): ADR-014: Reporting is one read-only route that reuses the Transactions timeframe resolver and picker, moved to shared modules — one definition of a timeframe on both pages, with no migration or new dependency
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): A top merchant's transactions load when opened, paged, and are addressed by rank — all of them in the page would be too large for All time, and a merchant name in the address would reach the access log
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): Series are ranked once by net spend for chart and breakdown, and a chosen category's breakdown is its top five merchants plus All other merchants — colours match and the table stays small
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): Bars outside the data have no link, and yearly bars of a custom range are trimmed to the data at both ends — a link would fall back to another month, and a mistyped year would draw thousands of bars
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): Static file addresses come from one template helper, static_url, with the version held on app.state and settable through a keyword-only create_app argument (ADR-015) — the PRD needs every address versioned and tests need to run the app as other versions without patching
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): What changed filters to regular merchants before the five-per-side limit, and still judges nothing to compare on all merchants (ADR-016, amends ADR-014) — otherwise one-offs crowd the list, or the panel vanishes where the PRD wants the empty message

## Decomposition (RUN-2026-12-28-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): Increment 6 is one milestone M8 in six tasks, with the shared timeframe code moved first as its own task - the PRD is one usable increment and the architecture review asks for the refactor first
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): AT-157 is superseded by AT-173 and T051 deletes its test file - PRD 006 moves the chart to Reporting and that file holds no other test
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): The report change text includes the direction word, difference, percentage, previous timeframe and its amount, such as up 210.00 dollars (60%) from October 2026 (350.00 dollars) - the PRD examples need both the month wording and the custom range amount
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): The change intake row for AT-157 now quotes the PRD sentence that names it and names AT-173 as its replacement - the increment check refused it as unlisted; what may be superseded is unchanged
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): Correction to the earlier Decomposition entry on the AT-157 row of the change intake: the increment check refused AT-157 because the heading of the Behaviour Changes section carried a required-marker comment, so the check never read the table, not because the row was missing; the heading is now exactly Behaviour Changes, the edited row stays, and what may be superseded is unchanged
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): Increment 7 is one milestone (M9) with two independent tasks, T055 static addresses then T056 regular spending — each PRD change is a small vertical slice, and the upgrade fault goes first
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): AT-178 is superseded by AT-193 as well as AT-177 by AT-192 — AT-178 looks the panel up by its old heading, which the PRD renames, so it cannot pass unedited
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): The increment check refused AT-177 and AT-178 because the heading of the Behaviour Changes section in the increment 7 change intake carried a required-marker comment, so the check did not read the table; the heading is now exactly Behaviour Changes, the table is unchanged, and PRD 007 covers both supersessions

## T049 Plan (RUN-2026-12-28-T049-PLAN)

- T049 (RUN-2026-12-28-T049-PLAN): The timeframe_picker macro takes (timeframe, date_format, href, action, hidden=()), where href builds a link from address parameters and hidden is name/value pairs with empty ones left out; it includes the column wrapper around picker, arrows, range form and error — ADR-014 names only the action and hidden fields, and each page builds its own addresses
- T049 (RUN-2026-12-28-T049-PLAN): services/transactions.py re-exports TimeframeView explicitly with the import form 'TimeframeView as TimeframeView' — mypy strict forbids implicit re-export and existing tests use transactions.TimeframeView
- T049 (RUN-2026-12-28-T049-PLAN): Add one unit test of timeframes.resolve_timeframe and one rendering test of the macro with another action and extra hidden fields, editing no existing test — existing tests cover Transactions only, not the reuse this task exists for

## T050 Plan (RUN-2026-12-28-T050-PLAN)

- T050 (RUN-2026-12-28-T050-PLAN): Reporting All time shows no comparison line at all, not the No earlier data to compare message — PRD 006 says All time has no comparison, and that message is about data not going back far enough
- T050 (RUN-2026-12-28-T050-PLAN): An unchanged spend reads no change from the previous timeframe and its amount; a percentage is rounded halves away from zero and shown (even 0 percent) whenever the previous spend is above 0 — the page contract only words up and down
- T050 (RUN-2026-12-28-T050-PLAN): A timeframe with no spending keeps the total card and its comparison, and shows No spending in this timeframe below it where the reports go — the fall from the previous timeframe is still useful
- T050 (RUN-2026-12-28-T050-PLAN): The Reporting category form has an Apply button inside noscript, and its own select markup with the colour dot instead of the category_select macro — the form must work without JavaScript for sighted users, and the macro is built for edit forms
- T050 (RUN-2026-12-28-T050-PLAN): reporting and reporting-phone are added to the screen tests in T050, seeded with the design history, although they have no mockup — design standard section 8 names them and QA needs the screenshots

## T050 Build (RUN-2026-12-28-T050-BUILD)

- T050 (RUN-2026-12-28-T050-BUILD): The Reporting total card counts a single row as 1 purchase or refund — the plan says N purchases and refunds, singular for 1, without wording the singular

## T050 QA (RUN-2026-12-28-T050-QA)

- T050 (RUN-2026-12-28-T050-QA): With only hidden transactions, Reporting shows the same empty state as with none, without a link to the hidden rows — ADR-011 says a database with only hidden rows behaves as if empty and requires Show hidden on the Transactions list only; Dashboard and Insights read the same visible range

## T054 Plan (RUN-2026-12-28-T054-PLAN)

- T054 (RUN-2026-12-28-T054-PLAN): The months beside each other show net category spend (purchases minus refunds), so a month where refunds beat purchases shows a negative amount with a minus sign — it matches how spend is counted elsewhere, and only months with no rows show zero
- T054 (RUN-2026-12-28-T054-PLAN): When no merchant is above its own average, the merchant heading and list are left out while the months and the See in Reporting link stay — refunds and per-merchant averages can leave none, and an empty list would say nothing
- T054 (RUN-2026-12-28-T054-PLAN): Merchants with equal increases are ordered by name, months are labelled in full (November 2026) and amounts show in full with cents — matches the other insight rules and the PRD examples
- T054 (RUN-2026-12-28-T054-PLAN): The added wording is Month by month, Behind the increase, up (amount), New and See in Reporting, placed full width under the recommendation header and above Not relevant — avoids other rules' title text and fits a phone
- T054 (RUN-2026-12-28-T054-PLAN): The hidden equivalence test calls the new merchant query directly in its snapshot — its seed data is not guaranteed to produce a category increase, so the page result alone might not exercise the query

## T054 Build (RUN-2026-12-28-T054-BUILD)

- T054 (RUN-2026-12-28-T054-BUILD): Added one blank line inside a Python code block in factory/work/T054/plan.md — ruff format --check covers that file and lint failed without it; whitespace only, no change to the plan's content

## T054 QA (RUN-2026-12-28-T054-QA)

- T054 (RUN-2026-12-28-T054-QA): The unreadable recommendation header at 390 px on Insights is non-blocking for T054 and needs its own follow-up task — the header row is unchanged from the base commit, cards without the new block show it too, the new block itself lays out correctly and the page does not scroll sideways

## T051 Plan (RUN-2026-12-28-T051-PLAN)

- T051 (RUN-2026-12-28-T051-PLAN): The Spend over time panel shows in a timeframe with no spending, as empty bars under the existing message — AT-171 reads the ten bars of such a range
- T051 (RUN-2026-12-28-T051-PLAN): The All other series appears only when it has a non-zero value in some bar — AT-166 expects only the categories with spend, and an all-zero legend entry says nothing
- T051 (RUN-2026-12-28-T051-PLAN): Narrow-screen bar labels are weekday initial and day (week), day number (other day bars), month initial and two-digit year; the hidden table first column is headed Day, Month or Year — ADR-014 asks for short labels without naming them
- T051 (RUN-2026-12-28-T051-PLAN): The screen reader table becomes visible while one of its links has keyboard focus — the design standard requires visible focus on every interactive element
- T051 (RUN-2026-12-28-T051-PLAN): The selected-bar outline code is removed from charts.js while the bar data still carries selected -1 as ADR-014 lists — no page draws an outline any more
- T051 (RUN-2026-12-28-T051-PLAN): A chart whose values are all zero gets a y-axis maximum of 100 currency units — otherwise the axis labels repeat zero

## T051 Build (RUN-2026-12-28-T051-BUILD)

- T051 (RUN-2026-12-28-T051-BUILD): Added two blank lines to the Python block in factory/work/T051/plan.md — ruff format --check covers Markdown code blocks, so lint failed on it; whitespace only, the plan's content is unchanged
- T051 (RUN-2026-12-28-T051-BUILD): Removed the unused import pytest from test_f06_dashboard_reporting.py along with its skip decorators — lint rejects the unused import; no assertion or input changed

## T051 QA (RUN-2026-12-28-T051-QA)

- T051 (RUN-2026-12-28-T051-QA): Narrow-screen month bar labels stay as month initials with no year, even when the bars span more than one year; no change in this task — the T051 plan records initials for the short labels ADR-014 asks for, design standard section 8 year rule applies to the full labels, and the tooltip title and hidden table still carry the year

## T051 Build (RUN-2026-12-28-T051-BUILD-2)

- T051 (RUN-2026-12-28-T051-BUILD-2): Installer test harness retries transient upstream errors (curl shim for https requests that leave the container, and the install.func fetch); product scripts, acceptance tests and CI unchanged — CI failed on 503s from raw.githubusercontent.com

## T051 QA (RUN-2026-12-28-T051-QA-2)

- T051 (RUN-2026-12-28-T051-QA-2): On touch a tap on a linked month or year bar opens it at once and stays so, with no extra tap to read the tooltip — ADR-014 and PRD 006 say pressing the bar opens the month or year, and the opened page shows the same amounts

## T052 Plan (RUN-2026-12-28-T052-PLAN)

- T052 (RUN-2026-12-28-T052-PLAN): The All other merchants row is the net spend of every merchant outside the named five, and its previous amount is the previous total less the named five's previous spend — rows and changes then add up to the total and its change; the row appears only when another merchant has a purchase or refund in the timeframe
- T052 (RUN-2026-12-28-T052-PLAN): Breakdown share is of the sum of the rows with positive spend, and a row with zero or negative spend shows a dash — the shares then match the doughnut slices and the Dashboard
- T052 (RUN-2026-12-28-T052-PLAN): The doughnut centre shows the total and the number of categories or merchants with positive spend, and the doughnut is left out when no row is positive — the All other merchants slice stands for several merchants, and an empty ring says nothing
- T052 (RUN-2026-12-28-T052-PLAN): The reporting screenshot tests stay with T053, and T052 checks phone, desktop and dark layout in the Reporting browser test — the T053 task file lists those screens in its scope

## T052 QA (RUN-2026-12-28-T052-QA)

- T052 (RUN-2026-12-28-T052-QA): Keep the All other merchants row as planned: it appears only when an unnamed merchant has a purchase or refund in the timeframe, so when a merchant spent only in the previous timeframe and no other merchant is unnamed, the row changes do not add up to the total change — plan criterion 3 and the Plan decision set that condition and no acceptance criterion requires the changes to add up; What changed (T053) lists merchants of either period

## T053 Plan (RUN-2026-12-28-T053-PLAN)

- T053 (RUN-2026-12-28-T053-PLAN): What changed is shown whenever there is a comparison, including a timeframe with no spending if the earlier one had some; it is absent with no comparison or with neither timeframe having spending — the PRD hides it only when there is nothing to compare
- T053 (RUN-2026-12-28-T053-PLAN): In What changed, unchanged merchants are left out, equal changes are ordered by name, and an empty half says Nothing rose or Nothing fell — the PRD example states Nothing fell and does not cover ties
- T053 (RUN-2026-12-28-T053-PLAN): Top merchants and Biggest purchases are left out, heading too, when they have nothing to list; See all transactions shows whenever any transaction exists — no extra empty messages beside No spending in this timeframe
- T053 (RUN-2026-12-28-T053-PLAN): An opened top merchant lists its purchases and refunds only, newest date then newest id, refunds with a minus sign and Refund tag, with page links that swap inside the panel — the list then matches the count and spend on the row
- T053 (RUN-2026-12-28-T053-PLAN): An HTMX request to open a rank that is no longer in the list gets a short fragment asking to reload the page — returning the whole page would nest it inside the panel
- T053 (RUN-2026-12-28-T053-PLAN): From 1024 px Breakdown (7 of 12 columns) sits beside Top merchants (5), with What changed and Biggest purchases full width; phones show all ten merchants with no Show more button — follows the Dashboard cards and design section 8
- T053 (RUN-2026-12-28-T053-PLAN): The reporting and reporting-phone screens use the busy-month seed and open the first merchant — the plain design history has too little November spending to show the reports

## T053 Build (RUN-2026-12-28-T053-BUILD)

- T053 (RUN-2026-12-28-T053-BUILD): MerchantPanel also carries the resolved category id, so the fragment's page links name the same category as the full page — an unknown category in the address is not copied into links

## T053 QA (RUN-2026-12-28-T053-QA)

- T053 (RUN-2026-12-28-T053-QA): Keep New in What changed as recorded: previous spend of 0 or less, so a refund-only merchant with nothing spent in either timeframe can also show New (under Spending down, or under Spending up the month after) — ADR-014, the task criteria and plan criterion 4 define New that way; PRD 006 says no spend in the previous timeframe, which these cases also meet; narrowing New to a positive current spend is left as a follow-up for the milestone review
- T053 (RUN-2026-12-28-T053-QA): Keep opening a top merchant by rank: on a page left stale by an import or edit elsewhere, the panel can list the merchant now at that rank — ADR-014 puts only the rank in the address so that merchant names stay out of the access log, and accepts that open=N can point at a different merchant after an import or edit

## T056 Plan (RUN-2026-12-28-T056-PLAN)

- T056 (RUN-2026-12-28-T056-PLAN): The empty state of Changes in regular spending is one muted paragraph with test id mover-none, not the icon empty_state macro — it matches the Nothing rose and Nothing fell lines inside the same card
- T056 (RUN-2026-12-28-T056-PLAN): A merchant with spend in the previous timeframe means a non-zero net spend, as today, when judging nothing to compare — keeps the current hide rule unchanged
- T056 (RUN-2026-12-28-T056-PLAN): The regular window function returns an inclusive first and last day and the new query filters date <= last — the day after 31 December 9999 does not exist
- T056 (RUN-2026-12-28-T056-PLAN): Reword the existing Unreleased CHANGELOG line about what changed instead of adding a Changed entry — the task asks for edits where the panel is described
- T056 (RUN-2026-12-28-T056-PLAN): The Reporting screen test asserts a risen and a fallen row, and the hidden equivalence seed gains a merchant with two visible months and one hidden — so the screenshot shows the lists and the new query is really tested against hidden rows

## T056 QA (RUN-2026-12-28-T056-QA)

- T056 (RUN-2026-12-28-T056-QA): Keep the regular-merchant window ending with December on the current year's Year view, so in January and February a merchant bought from monthly last year is not yet listed — PRD 007, ADR-016 and the task criteria define the window as the 12 months ending with the month the chosen timeframe ends in; anchoring it on the latest data is left for the milestone review

## T055 Plan (RUN-2026-12-28-T055-PLAN)

- T055 (RUN-2026-12-28-T055-PLAN): The unit test over hand-written CSS ignores Tailwind @source lines, and frontend/app.css is not changed — its @source path to web/static/js contains /static/ but is a build-time file path that no browser requests, so a plain substring check would fail on today's code
- T055 (RUN-2026-12-28-T055-PLAN): CHANGELOG entry goes under Unreleased in a new Fixed section — the change repairs stale files after an upgrade and alters nothing visible

## T055 QA (RUN-2026-12-28-T055-QA)

- T055 (RUN-2026-12-28-T055-QA): Keep the CHANGELOG entry as written and leave local Docker builds linking ?v=0.0.0 — PRD 007 Out of Scope and ADR-015 exclude distinct versions for builds with no version passed in; the changelog describes released versions, and release images and Proxmox installs always carry one
