# T045 — Timeframes on the Transactions page
Epic: E16
Milestone: M7
Depends on: None
Size: L
Priority: 80
Acceptance tests: AT-140, AT-141, AT-142, AT-143, AT-144, AT-145

## Summary

The Transactions page's month picker becomes a timeframe picker: Week, Month, Year, All time or Custom range (PRD 005 New Feature 2, ADR-013).

## Scope

In scope: `domain/periods.py`; the `week`, `year`, `from`/`to` parameters and `shown_from`/`shown_to`; the picker; labels, arrows, empty and error states; carrying the timeframe through filters, clear, paging, edit and delete `next`; updating the month-picker checks in `tests/integration/test_transactions_routes.py`; `CHANGELOG.md`.

Out of scope: the Dashboard's and Insights' month picker; row delete and bulk changes (T046, T047); continuous scrolling here.

## Acceptance Criteria

- The picker (test id `timeframe-picker`) is a row of links named `Week`, `Month`, `Year`, `All time`, `Custom range`, the current one marked `aria-current`. Month is what the menu opens; `?month=YYYY-MM` and `?month=all` list what they did.
- Week (Monday to Sunday, labelled `dd/mm/yyyy – dd/mm/yyyy` in the account's format), Month and Year keep the `‹ label ›` control (test ids `month-picker`, `month-label`, `month-prev`, `month-next`; enabled arrows are links, disabled ones have no `href`; accessible names give the unit), stopping at the first and last period with data. All time shows the label `All time` (test id `month-label`) and no arrows.
- A choice targets the period containing the last day of the one shown, or the nearest with data, as ADR-013 defines. A week or year wholly outside the data is clamped to the first or last with data.
- Custom range has no arrows; a GET form to `/transactions` with date inputs `from` and `to` (both required, inclusive), hidden `shown_from`, `shown_to` and the current filters, prefilled with the days of the timeframe shown. A To before From shows `The end date must be on or after the start date` with the typed values and lists the range already shown.
- An empty week, year or custom range says `No transactions in this timeframe`; an empty month and a filtered empty list keep their messages.
- Search, category and type stay on across timeframe changes; count and spend cover the whole timeframe with the filters; pages stay at 50. The timeframe is in the address and survives reload, paging, edit and delete. The navigation carries only a chosen month.
- `list_transactions` only gains keyword-only arguments with defaults. Period logic has table-driven unit tests (month and year ends, leap years).
- Works at phone width, light and dark, without JavaScript and with no CSP errors.
- AT-140 to AT-145 are enabled and pass; AT-003, AT-004, AT-044, AT-045 to AT-050 and AT-110 pass unedited.

## Notes

No mockup covers the picker. The driver's `choose_timeframe`, `timeframe_arrow` and `custom_range` read this contract.
