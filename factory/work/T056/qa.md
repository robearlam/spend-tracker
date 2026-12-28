# QA Review — T056: Changes in regular spending

Task: T056
Run: RUN-2026-12-28-T056-QA
Date: 2026-12-28
Base: 65ee693f2fea41ec4cde523b4484ab177c042002
Reviewed commit: 9dbe86b

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` was rerun for this review and passed 5/5 (lint, typecheck,
build, test with 3085 passed and 21 skipped, screens with 21 passed). There is one Low wording issue
and one spec question.

## Acceptance Criteria Review

Task criteria:

| Criterion | Result | Evidence |
|---|---|---|
| Listed only with a visible purchase in 3 or more calendar months of the 12 ending with the last day's month, across categories; filter before the five-per-side limit; amounts unchanged | Met | `regular_merchants` filters on purchase, `VISIBLE` and `date` from first to last inclusive, counts distinct `%Y-%m`, and has no category condition. `_movers` takes the window from `scope.after - 1 day` and filters both periods before `movers`. Unit tests cover 2 against 3 months, two purchases in one month, the 12th and 13th month, later in the end month, the limit and category choice. AT-192, AT-194, AT-196, AT-198 |
| Window stays within `date.min` and `date.max`; unit tests cover edges, refunds, hidden rows, category and limit | Met | `regular_merchant_window` uses `calendar.monthrange` for the last day and returns `date.min` when the month index is before year 1. Eight parametrised cases in `test_periods.py`; the other cases are in `test_reporting_service.py` |
| "Nothing to compare" judged before the filter; heading and `from`; empty message with no columns; `Nothing rose` / `Nothing fell` | Met | `_movers` returns None on `count == 0 and not any(earlier.values())` before reading the regular set, the same hide rule as before. The template renders `mover-none` alone when both lists are empty, and otherwise the two-column grid as before. AT-192, AT-193, AT-196, AT-197 and a unit test for the empty-timeframe case |
| No `New` marker or `mover-new` | Met | Removed from the template, `Mover` and `tests/support/site.py`; a search of `src` and `tests` finds no `mover-new`. The Insights `is_new` fields are untouched |
| AT-177 and AT-178 removed, nothing else in that file edited | Met | The diff of `test_f12_reporting_reports.py` is those two functions only; lint passes, so no import is left unused. AT-192 and AT-193 cover the behaviour that replaces them |
| All time performance test passes | Met | Passed in the full test run. All time has no comparison, so the new query does not run there |
| AT-192 to AT-198 enabled and passing | Met | The acceptance diff is only the seven `skip` decorators and the unused `import pytest`; `acceptance.toml` marks them enabled; the test run passed |
| Design standard at desktop and phone, light and dark | Met (dark by inspection only) | `reporting.png` and `reporting-phone.png` were read: new heading, one risen and one fallen row, two columns on desktop and one on phone. There is no mockup. Dark mode and the empty state were not rendered; both use only existing token classes (`text-ui-muted`, `text-sm`) |

Plan criteria 1 to 10 restate these and are met on the same evidence. The PRD 007 examples are each
covered by AT-192 to AT-198.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `services/reporting.py:399`: in January and February the current year's Year view can show no changes although merchants were bought from monthly last year | Spec question, not a defect. The behaviour is real (the window for Year 2027 is January to December 2027), and it is what PRD 007, ADR-016 and the task criteria require. Recorded as I-2 and in the decision log |
| 2 | `CHANGELOG.md:22`: "at least three months of the last twelve" reads as up to today | Confirmed, Low. The code counts the twelve months ending with the timeframe's last month, as the README says. Recorded as I-1 |

## Issues

### Blocking

None.

### Non-blocking

- **I-1 (Low)** `CHANGELOG.md:22`: "merchants bought from in at least three months of the last twelve"
  does not say which twelve months. Viewing March 2025 judges April 2024 to March 2025. The build used
  the plan's wording. It does not block because it is release-note wording only and the README states
  the rule correctly.
- **I-2 (spec question)** Year view early in a year: a merchant bought from in every month of 2026 and
  once in January 2027 is not regular on Year 2027, so its fall is not listed. Resolution: keep the
  behaviour as specified. It does not block because it follows PRD 007 (where the rule is marked
  assumed) and ADR-016.

## Test Coverage Review

- Each criterion has a test that would fail without the change: AT-192 to AT-198, the window table,
  and the service tests for months counted, refunds, repayments, hidden rows, the five places and the
  category choice.
- The hidden equivalence test gains a merchant with two visible months and one hidden, so it would
  fail if `regular_merchants` dropped `VISIBLE`.
- Changed unit tests keep their assertions apart from dropping `is_new`; the two that gained seed
  rows did so to make their merchants regular, with the same expected changes.
- No new or changed test defines a stand-in for an internal interface.
- `.github/` is unchanged. No migration, route or dependency was added.
- Not checked: dark mode and the empty-state panel were not rendered.

## Follow-ups

Candidate follow-up task (small):

- Reword the CHANGELOG line to "at least three of the twelve months ending with the timeframe's last
  month" (I-1).

For the milestone review: whether the window on a partly elapsed year should end with the latest
month that has data (I-2). This would change PRD 007 and ADR-016.
