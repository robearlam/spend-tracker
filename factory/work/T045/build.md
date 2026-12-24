# Build Record — T045: Timeframes on the Transactions page

Task: T045
Run: RUN-2026-12-24-T045-BUILD
Date: 2026-12-24

## Summary

The Transactions page now shows a week, month, year, all time or a custom date range, following
the plan and ADR-013.

- `domain/periods.py` holds the pure period logic. `MONTH_NAMES` moved to `domain/months.py`.
- `list_transactions` gained keyword-only `week`, `year`, `date_from`, `date_to`, `shown_from`
  and `shown_to`, and `TransactionList` gained `timeframe`.
- The page has the timeframe picker, the period control, the range form with its error, and the
  new empty state. It needs no JavaScript.
- The edit drawer's `next` is now the canonical address of the listed page.

Plan carry-forwards, checked against the plan and done: only the range form holds `from` and `to`
(the filter form's inputs sit outside it, linked with `form="list-filters"`); a picker choice uses
the target period when it has data and only then falls back; the unused `import pytest` and
`PENDING` were removed from the acceptance file with no assertion changed; `shown_from` and
`shown_to` are arguments of `list_transactions`.

## Files Changed

- `src/spend_tracker/domain/periods.py` (new)
- `src/spend_tracker/domain/months.py`, `domain/errors.py`
- `src/spend_tracker/db/repositories/transactions.py` (`latest_date_before`)
- `src/spend_tracker/services/transactions.py`
- `src/spend_tracker/web/formatting.py`, `web/routes/transactions.py`
- `src/spend_tracker/web/templates/transactions/index.html`, `macros/month_picker.html`
- `tests/unit/test_periods.py` (new), `tests/unit/test_transactions_service.py`
- `tests/integration/test_transactions_routes.py`, `test_transactions_browser.py`,
  `test_hidden_equivalence.py`
- `tests/acceptance/test_f06_timeframes.py`, `factory/backlog/acceptance.toml`
- `CHANGELOG.md`

In the existing route tests, the all-time label check now reads `All time`, and the "disables both
arrows" test now checks that all time has no arrows, as the plan lists.

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` (first run) | FAIL, 4/5: lint only (two f-strings without placeholders in a new test). typecheck, build, test (2645 passed, 37 skipped), screens (19 passed) passed |
| `factory/validate lint` | FAIL: one new test file needed formatting; fixed |
| `factory/validate all` (final) | PASS, 5/5: lint; typecheck (270 source files); build; test 2645 passed, 37 skipped; screens 19 passed |

The skipped tests include the installer container tests (they need Docker), which were not run
here.

Screens: `factory/screens/transactions.png` and `transactions-phone.png` were compared with the
design. The difference is the new picker above the month control, which has no mockup. The custom
range with its error (phone, dark) and the week view (desktop, light) were also checked with
temporary screenshots from the browser test; that temporary code was removed before the final run.
On the phone the picker wraps, with `Custom range` on a second row.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f06_timeframes.py`, skip decorators removed and `enabled = true`:
AT-140, AT-141, AT-142, AT-143, AT-144, AT-145. All pass.

## Assumptions and Follow-ups

- No new decisions, dependencies, schema changes or CI changes.

## Standards Additions

- Design standard: query parameters of `/transactions` now include `week`, `year`, `from`, `to`,
  `shown_from` and `shown_to`; element ids `#list-filters`, `#range-from`, `#range-to`,
  `#range-error`.
- Design standard: the `month_picker` macro takes `unit`, `arrows` and `wide`.
- Error message in use: `The end date must be on or after the start date` (`DateRangeError`).
- Period logic lives in `domain/periods.py`; month names in `domain/months.py` (`MONTH_NAMES`).
