# QA Review — T006: Transactions list and display formats

Task: T006
Run: RUN-2026-12-20-T006-QA
Base commit: 26f4613fa2c383a2af48b7a76fdd0cb9fe926dd3

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test with 771 passed and 56 skipped, screens with 10 passed and 9 skipped). No blocking issue. Four non-blocking items are listed below.

## Acceptance Criteria Review

1. Month listing. Met. `services/transactions.py::_resolve_month` falls back to the latest month for omitted, malformed or out-of-range input. An in-range empty month is kept, and `all` means every month. The date range is `>= first` and `< first of next` on the indexed `date` column. Order is date desc, then id desc (`list_page`).
2. Filters and paging. Met. The filters combine through `_conditions`. `%`, `_` and the escape character are escaped in `_like_pattern`. A non-numeric or unknown category and an unknown type are ignored. The page is clamped with `min(max(page, 1), page_count)`.
3. Row content. Met. Rows have `<time datetime>`, a mono description, a category tag, the money filter, a refund shown as green `−` with a Refund tag, a repayment muted with "—" and no edit button, and a disabled edit button on other rows. `edited` and `note` render only when set. Merchant is `sr-only` (deviation, see below).
4. Header summary. Met. `count_and_spend` computes purchases minus refunds in SQL, with repayments as 0. The screens output shows "2 transactions · spend −$3.01", which is the November refund of $22.00 against the purchase of $18.99.
5. Month picker. Met. Previous and next are disabled (not links) at the ends. `month=all` shows "All months". The nav carries `?month=` for Dashboard, Transactions and Insights (`nav.html`, `frame.html`).
6. Empty states. Met. There is an import empty state with status 200, and a "No transactions match" state with a Clear filters link that keeps the month (`Links.cleared`).
7. Phone layout. Met. `factory/screens/transactions-phone.png` shows day headings, cards, a full-width search and chips. The browser test covers the 44 px targets. Same-day rows render as separate cards, which the plan accepted. The "To review" chip and the "Load more" control are absent, which the plan deferred.
8. Display formats. Met. The `money` and `date` filters are used throughout. AT-004, AT-005 and AT-007 pass unchanged.
9. Screens. Met. `factory/screens/transactions.png` and `transactions-phone.png` were compared with the mockups. Layout, filter bar, table columns, the Refund tag, the month picker, the pagination footer and the phone cards all match. The differences are seed-data differences (2 rows against 143) and slots deferred by plan (To review tag, Note, the review badge).
10. Auth redirect. Covered by the route integration tests, and the route is behind the global dependency.
11. `factory/validate all` passes, reproduced here.

Acceptance tests enabled (AT-004, 005, 007, 016, 027, 028, 029): the diff shows only the skip decorators deleted and `acceptance.toml` flipped to `enabled = true`. No assertions were touched. AT-003 stays pending. No earlier acceptance assertion was weakened.

Deviations from the plan:
- Merchant is `sr-only`. It is still readable by the driver and there is a decision-log entry. Non-blocking.
- The hidden `month` input always carries the resolved month, including `all`. This is harmless and more robust, because the form never silently changes month. Non-blocking.
- `month_options` was dropped from `TransactionList`. Nothing used it. Non-blocking.
- The singular "1 transaction" reads better and does not conflict with a criterion.

No `.github/workflows/` change. No schema change. No inline style or script. The design-standard rules for layers, tokens and no hex values were kept, and the lint hygiene check passes.

## Correctness Pass Findings

1. `db/repositories/transactions.py:56` (ilike is ASCII-only in SQLite, so "café" will not match "CAFÉ NERO"). Confirmed, but only as a limitation. The PRD asks for case-insensitive search and the statement readers' fixtures are ASCII. Non-blocking (see Issues 1).
2. `domain/months.py:41` (`shift_month('9999-12', 1)` gives `'10000-01'`, and `_split` then raises). Confirmed in principle, but it needs transactions dated in year 9999. Unreachable with real statements. Non-blocking (see Issues 2).
3. `tests/acceptance/test_f01_login.py:16` (`PENDING_PASSWORDS` unused, and AT-016 enabled). Un-skipping `test_f01_reset_password_command_sets_a_new_password` belongs to T006: `acceptance.toml` maps AT-016 to `task = "T006"` and the plan lists it as AT-016. The dead constant is confirmed unused (the grep matches only its definition). The plan told Build to leave it, and ruff does not flag it. Removal is cosmetic. Non-blocking (see Issues 3).
4. `services/transactions.py:417` (arrows step by calendar month). Rejected as a defect. The plan (criteria 1 and 5) and the design standard define a calendar-month picker, and an in-range empty month is meant to show an empty state. The report's line number does not exist (the file has 214 lines), but the behaviour is in `list_transactions`. Recorded as a spec question in the decision log.

## Issues

1. Low, non-blocking. Search is ASCII-only case-insensitive for non-ASCII merchants. It does not break a criterion in normal use, and the fix (a Python-side fold or a registered SQLite collation) can be a follow-up.
2. Low, non-blocking. `month_bounds` and `shift_month` overflow at year 9999, and below year 1. This is unreachable with real data, and the page would 500 only for a database holding year-9999 dates.
3. Low, non-blocking. The unused `PENDING_PASSWORDS` constant in `tests/acceptance/test_f01_login.py` can be deleted in a later cleanup. This is not an assertion change, but the plan said to leave it.
4. Low, non-blocking, spec question. The month arrows do not skip empty months. They follow the plan and the design standard. If the owner wants "nearest month with data", that needs a PRD change.

## Test Coverage Review

- `tests/unit/test_months.py`: month ends, 31 Dec to 1 Jan, 29 Feb 2028, a 2027 range, shifts across the year, invalid input.
- `tests/unit/test_transactions_service.py`: month fallback, filters combined, paging boundaries, spend maths with a refund and a repayment, and escaping of `%` and `_`.
- `tests/integration/test_transactions_routes.py` (32 tests): auth redirect, filters, pagination, empty states, picker states, nav carry, row content, and unchanged stored values after a Settings change.
- `tests/integration/test_transactions_browser.py`: phone day headings, 44 px chips, autosubmit, and no CSP console errors.
- The seven enabled acceptance tests use the real `Site.transactions` driver and shared builders. No new test defines its own stand-in of an internal interface.

Every criterion has a test that would fail without the change. No check was left unrun.

## Follow-ups

Candidate follow-up task (all non-blocking): small hardening of the month helpers and search. Clamp `shift_month` and `month_bounds` to years 1 to 9999. Make search fold non-ASCII case. Delete the unused `PENDING_PASSWORDS` constant.
