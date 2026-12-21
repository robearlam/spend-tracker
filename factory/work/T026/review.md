# QA Review — T026: Statement reader and column-correction edge cases

Task: T026
Run: RUN-2026-12-21-T026-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test 2090 passed / 12 skipped, screens 19 passed). No acceptance test file changed. I did not check `.github/` with git (the guard refuses it), but the build record states no CI change and the file list in the diff stat has no workflow file.

## Acceptance Criteria Review

1. Reader, zero-decimal: met. `amounts.py` caps the trailing run at `MAX_TRAILING_WHOLE_AMOUNTS` (2) and drops leading-zero numbers. Parametrised unit tests added; build record shows they failed first.
2. Totals fallback: met. `_labelled_amount` requires exactly one label, no other label, and takes the first own-currency amount after it. `Total ...` pass unchanged.
3. Tables: met. `extractor.py` reads all text lines first and calls `_tables` only when no line passes `is_header_line`. Integration test spies on `extract_tables`.
4. Empty re-read: met. `_reread` raises `EmptyRereadError` before `pending.payload` is assigned; route returns 400 with a `correction-notice` callout. Unit and route tests.
5. Inapplicable correction: met. `correct_file` checks `two_dates_seen` / `balance_column_found` and raises `CorrectionNotApplicableError`; 404 cases are preserved via `_correctable`.
6. Layout upsert: met. Single `ON CONFLICT` upsert with coalesce; new `test_statement_layouts.py`. The race test is sequential, not truly parallel (noted in the build record); it still reproduces the old read-then-insert failure.
7. Clear layout: met. `clear_layout` service, `POST /import/layout/clear`, 303 to `#file-N`, button gated on `layout_stored`; route tests cover CSRF, unauthenticated and 404 cases.
8. Template whitespace: met.
9. Screens: met. `factory/screens/import-preview.png` shows the `Duplicates skipped` block, the `1 duplicate` pill and the "1 duplicate skipped" stat card, with the layout matching the mockup. The data differs (10 rows against the mockup's 52), which is expected for fictional seed data.
10. `factory/validate all`: met, reproduced.

## Correctness Pass Findings

1. [important] `amounts.py:93`, first two of the trailing run kept. Not a defect against the spec: criterion 1 says "taking the first two of the run". The scenario `01/02 Shop 12 1500 20000` (a whole-number store code before the amount) is the opposite ambiguity, and the plan's Risks note the same limit, fixed by "There is no balance column". Recorded as a spec question (decision logged), non-blocking.
2. [important] `extractor.py:41`, tables skipped when any page has a header-like line. A real but narrow limitation, and the plan's Risks and Decisions record it. Spec question (decision logged), non-blocking. It needs a header found only in a table plus a header-like line on a later page; before this task tables were always read.
3. [nit] `imports.py:635`, repeated `no_balance` now returns 400. Intended: criterion 5 and the test plan say "a repeated no_balance is refused". Rejected.
4. [nit] `imports.py:685`, `clear_layout` keeps the stored layout when the re-read is empty. Matches the plan ("keep the keep-previous guard") and the logged build decision. An empty read without the layout means the file was already effectively unreadable. Rejected as a defect; at most a Low cleanup.
5. [nit] `totals.py:38`, first amount after the label. Matches criterion 2. For a decimal currency the `2` in `Credits 2 items $15.00` is not a money token, so the scenario reads 1500 correctly; only a zero-decimal currency could misread it. Rejected.

## Issues

1. Low, non-blocking: the tables-skip rule differs from the signature rule (correction pass finding 2). Accepted in the plan and unlikely in practice.
2. Low, non-blocking: the trailing-run cap assumes the store code follows the amount and balance (finding 1). A documented limit with a user correction available.
3. Low, non-blocking: the concurrent-upsert test is sequential, not parallel. It still reproduces the failure mode, and `ON CONFLICT` is atomic by construction.

## Test Coverage Review

- Each criterion has a test that fails without the change. The build record shows the JPY cases failing first.
- No acceptance test touched, so no weakened active assertion. The one replaced unit test (`test_no_balance_on_a_statement_with_balances_leaves_the_file_unreadable`) is superseded by criterion 4 and is not an acceptance test.
- No new test defines its own stand-in of an internal interface; the unit tests use `FakePdfExtractor` and `FakeClock`.
- Screens test asserts that `Duplicates skipped` is visible.

## Follow-ups

Candidate task: derive `needs_tables` from the same "header before first dated line" rule as the signature, and consider anchoring the zero-decimal trailing-run cap on the last two numbers when more than two whole numbers trail the line (with a layout-aware tie-break). Both are low priority.
