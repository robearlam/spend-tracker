# T056 — Changes in regular spending
Epic: E21
Milestone: M9
Depends on: None
Size: M
Priority: 90
Acceptance tests: AT-192, AT-193, AT-194, AT-195, AT-196, AT-197, AT-198

## Summary

Reporting's "What changed" panel becomes "Changes in regular spending": only merchants the user buys from again and again are listed (PRD 007 change 2; ADR-016).

## Scope

In scope: `REGULAR_MERCHANT_MONTHS` and `REGULAR_MERCHANT_WINDOW_MONTHS` in `domain/thresholds.py`; the window function in `domain/periods.py`; the regular-merchant query in `db/repositories/reports.py` and its hidden equivalence test; the filter in `services/reporting.py`; `reporting/_what_changed.html`; removing `Mover.is_new` and `mover-new`; updating unit, integration and screen tests of the panel; `CHANGELOG.md` and README where they describe the panel.

Out of scope: Insights (including its own `New` marker and "Biggest risers"), Biggest purchases, how merchant names are derived, marking merchants by hand, a migration.

Design: no mockup; follow design standard sections 8 (panel name, `mover-none`).

## Acceptance Criteria

- A merchant is listed only if it has a visible purchase (not a refund or repayment) in at least 3 different calendar months of the 12 whole months ending with the month of the chosen timeframe's last day, across all categories. The filter applies before the five-per-side limit; amounts stay as today.
- The window never goes before `date.min` or past `date.max`; unit tests cover its edges, refunds, hidden rows, category choice and the five-per-side limit.
- "Nothing to compare" is judged on all merchants, before the filter, and then there is no panel. Otherwise the heading is `Changes in regular spending` with `from <previous timeframe>`; with both lists empty it shows `No changes in your regular spending` (`data-testid="mover-none"`) and no columns; with one empty it still says `Nothing rose` or `Nothing fell`.
- No `New` marker or `mover-new` element remains in this panel.
- The superseded tests are removed from `tests/acceptance/test_f12_reporting_reports.py`: `test_f12_what_changed_lists_the_merchants_that_rose` (AT-177) and `test_f12_what_changed_is_hidden_with_nothing_to_compare` (AT-178), with any import only they used. The file's other tests are not edited.
- The All time performance test still passes (under 1 second).
- AT-192 to AT-198 are enabled (only the skip decorators deleted) and pass.
- The panel follows the design standard at desktop and phone width, in light and dark.
