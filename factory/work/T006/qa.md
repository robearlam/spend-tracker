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
4. Header summary. Met. `count_and_spend` computes purchases minus refunds in SQL, with repayments as 0.
5. Month picker. Met. Previous and next are disabled (not links) at the ends. `month=all` shows "All months". The nav carries `?month=` for Dashboard, Transactions and Insights.
6. Empty states. Met. Import empty state with status 200, and "No transactions match" with a Clear filters link that keeps the month.
7. Phone layout. Met. `factory/screens/transactions-phone.png` shows day headings, cards, full-width search and chips. Browser test covers 44 px targets. Same-day rows are separate cards (accepted by plan). The "To review" chip is deferred by plan.
8. Display formats. Met. AT-004, AT-005 and AT-007 pass unchanged.
9. Screens. Met. Both screens compared with the mockups; differences are seed-data only or deferred slots.
10. Auth redirect. Covered by route integration tests and the global dependency.
11. `factory/validate all` passes, reproduced here.

Acceptance tests enabled (AT-004, 005, 007, 016, 027, 028, 029): only skip decorators deleted and `acceptance.toml` flipped. No assertions touched. AT-003 stays pending.

Deviations (merchant `sr-only`, hidden month input always set, `month_options` dropped, singular "1 transaction") break no criterion. No workflow, schema, inline style or script change.

## Correctness Pass Findings

1. `db/repositories/transactions.py:56`, ASCII-only case folding in `ilike`. Confirmed as a limitation. Non-blocking.
2. `domain/months.py:41`, overflow at year 9999. Confirmed in principle, unreachable with real statements. Non-blocking.
3. `tests/acceptance/test_f01_login.py:16`, unused `PENDING_PASSWORDS`. AT-016 is mapped to T006 in `acceptance.toml`, so un-skipping belongs here. Dead constant confirmed; plan said to leave it. Non-blocking.
4. Calendar-month arrows. Rejected as a defect: matches plan and design standard. Recorded as a spec question in the decision log. The cited line 417 does not exist (file has 214 lines).

## Issues

1. Low, non-blocking. Search is ASCII-only case-insensitive for non-ASCII merchants.
2. Low, non-blocking. `month_bounds` and `shift_month` overflow at year 9999 and below year 1.
3. Low, non-blocking. Unused `PENDING_PASSWORDS` constant can be removed later.
4. Low, non-blocking, spec question. Month arrows do not skip empty months, as planned.

## Test Coverage Review

- `tests/unit/test_months.py`, `tests/unit/test_transactions_service.py`, `tests/integration/test_transactions_routes.py` (32 tests) and `tests/integration/test_transactions_browser.py` cover each criterion.
- The seven enabled acceptance tests use the real `Site.transactions` driver and shared builders. No new test defines its own stand-in of an internal interface.

Every criterion has a test that would fail without the change. No check was left unrun.

## Follow-ups

Candidate follow-up task (all non-blocking): clamp `shift_month` and `month_bounds` to years 1 to 9999, fold non-ASCII case in search, and delete the unused `PENDING_PASSWORDS` constant.
