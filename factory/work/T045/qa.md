# QA Review — T045: Timeframes on the Transactions page

Task: T045
Run: RUN-2026-12-24-T045-QA
Date: 2026-12-24

## Verdict

Pass With Minor Issues

No blocking issue. One issue is worth a follow-up soon (Issues, 1): a transaction dated in the year 9999 makes the default Transactions view answer 500.

Validation reproduced with `factory/validate all`: PASS (5/5). Tests: 2645 passed, 37 skipped. Screens: 19 passed. The skipped tests include the installer container tests (they need Docker); they were not run.

## Acceptance Criteria Review

Criteria are those of the task file, with the plan's more detailed list checked alongside.

| Criterion | Result | Evidence |
|---|---|---|
| Picker of five links, current one `aria-current`; Month from the menu; `?month=YYYY-MM` and `?month=all` list what they did | Met | `transactions/index.html` nav; `_choices` returns the five in order; `clamp_month` behaviour is unchanged. AT-140, AT-142 and the existing month route tests pass |
| Week, Month, Year keep the label and arrows (units named, disabled ones without `href`, stopping at the data); All time shows `All time` and no arrows | Met | `month_picker` `unit` and `arrows`; arrows set only when `period.start > first` or `period.end <= last`. AT-141, AT-142, `test_week_and_year_arrows_name_their_unit`. Dashboard and Insights get the same markup as before (defaults) |
| A choice targets the period of the last day shown, else the nearest with data; week and year clamped | Met | `_choices` with `latest_date_before(target.end) or first`, `clamp_period`; service unit tests cover fall back, fall forward, data only after the anchor day, filters and hidden rows. Exception at year 9999, Issues 1 |
| Custom range form, inclusive dates, prefill; reversed range shows the message, the typed values and the shown range | Met | Template form and `_resolve_timeframe`. AT-143, AT-144, route tests for prefill, carried filters and the 200 error page. Year 9999 input, Issues 2 |
| Empty messages | Met | Template branches on `filtered`, then `listing.month`, then the new message. AT-144, `test_an_empty_week_year_or_range_says_so` |
| Filters stay on; count and spend cover the timeframe; pages of 50; timeframe survives reload, paging, edit and delete; navigation carries only a chosen month | Met | `Links` builds every URL from `timeframe.params`; filter inputs are linked with `form="list-filters"`; `current_url` is the canonical address and the drawer (edit and delete) returns to it. AT-145, clear, edit link and paging route tests |
| `list_transactions` only gains keyword-only arguments with defaults; table-driven period tests | Met | Six new keyword-only arguments, all defaulting to None; `tests/unit/test_periods.py` covers month and year ends and leap years |
| Phone width, light and dark, no JavaScript, no CSP errors | Met, dark mode not verified by viewing here | Plain links and GET forms, no inline script or style, no JS change. The new browser test checks picker targets of at least 44 px, no sideways scroll and no console errors at 390 px. Dark mode uses tokens only and `color-scheme: light dark`; no dark screenshot could be made here (the build record reports one check) |
| AT-140 to AT-145 enabled and passing; the listed earlier tests pass unedited | Met | The acceptance diff removes only the skip decorators, `import pytest` and `PENDING`. No other acceptance file changed |

**Screens.** `transactions.png` and `transactions-phone.png` were compared with their mockups. The new difference is the picker above the period control, which has no mockup (design standard section 7). On the phone, `Custom range` wraps to a second row, which the standard allows. Other differences come from the seeded data or earlier increments. The week and custom range views have no screenshot, so their appearance was checked from the markup only.

**Other checks.** The design matches the plan and ADR-013, and layer rules pass. `latest_date_before` uses `VISIBLE` and is covered by the hidden equivalence test. No schema, dependency or `.github/` change.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| 1. `domain/periods.py:89`: `_choices` builds the year of the anchor day and `date(10000, 1, 1)` raises | **Confirmed**, Medium, non-blocking (Issues 1). Confirmed by reading the code and the import path, not by running a request |
| 2. `services/transactions.py:201`: a custom range with To = 9999-12-31 is dropped without a message | The behaviour is as described and contradicts no criterion: it is the recorded design (years above 9998 are unusable, and an unusable date lists the shown range with no message). Spec question (Issues 2), added to the decision log |

## Issues

No blocking issues.

1. **Medium, non-blocking: a transaction dated in 9999 breaks the Transactions page.** `period_containing` (`src/spend_tracker/domain/periods.py:90`) builds `date(day.year + 1, 1, 1)`, and `_choices` (`src/spend_tracker/services/transactions.py:158`) calls it for the year on every request with data. The week of 9999-12-27 to 9999-12-31 overflows in the same way (line 84). The statement reader accepts any four-digit year and the import applies no date bound (`TRANSACTION_DATE_MIN` and the future limit are used only by the edit form).
   - Scenario: a statement line reads 01/03/9999 and is imported. `/transactions` from the menu and `?month=all` then raise, because the last date is the anchor. A typed address for an earlier month, such as `?month=2026-11`, still works. The row can't be opened from the list; deleting its import in Import history removes it.
   - Before this task only a December 9999 date broke the page, so the range of failing dates is wider now.
   - Why it doesn't block: it needs a statement that prints (or is misread as) the year 9999. No real statement does, the edit form refuses such a date, and no data is lost. This is an edge case outside normal use.
   - Suggested fix: cap the period end so it can't overflow (and the week's end likewise), or apply the date bounds at import.

2. **Low, non-blocking, spec question: a range ending in 9999 is ignored without a message.** `?from=2026-11-01&to=9999-12-31` with a shown range lists the shown range and resets the inputs. This follows the plan's recorded decision. Nobody needs that date, since any later year up to 9998 works.

3. **Low, non-blocking: two small test gaps.** `rel="next"` is checked for week and year but not for a custom range (the same `Links` code serves it). The `_current` helper in `tests/integration/test_transactions_routes.py` finds the current choice by a CSS class in a regex, so a styling change would break it.

## Test Coverage Review

| Criterion | Test that would fail without the change |
|---|---|
| Picker and current choice | `test_the_picker_links_to_each_timeframe_and_marks_the_current_one`, AT-140 |
| Week, year, all time, arrows | AT-141, AT-142, `test_week_and_year_arrows_name_their_unit`, `test_periods.py` |
| Choice targets and clamping | Service unit tests for choices and clamping |
| Custom range and error | AT-143, AT-144, range form and reversed range route tests |
| Empty messages | `test_an_empty_week_year_or_range_says_so` |
| Filters and timeframe carried | AT-145, clear, edit link and paging route tests |
| Visible rows only | `test_hidden_equivalence.py` (week, year and custom added) |
| Phone and CSP | `test_the_phone_chooses_a_custom_range_that_a_filter_change_keeps` |
| Year 9999 data | None (Issues 1) |

The two changed checks in the existing route tests (the `All time` label, and no arrows on all time) match the plan and the change PRD. No new or changed test defines a stand-in for an internal interface.

## Follow-ups

One candidate follow-up task: **keep the Transactions page working at the far end of the calendar.** Cap week and year ends so they can't overflow (or bound dates at import), with a test for a transaction dated 9999-03-01 and 9999-12-31 (Issues 1). The two test gaps in Issues 3 can go with it.
