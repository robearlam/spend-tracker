# Build Record — T053: Report top merchants, what changed and biggest purchases

Task: T053
Run: RUN-2026-12-28-T053-BUILD
Date: 2026-12-28
Commit: 2310f3b

## Summary

`GET /reporting` now shows Top merchants (beside the Breakdown from 1024 px), What changed,
Biggest purchases and a See all transactions link, all following the timeframe and category. A top
merchant opens to its transactions, by HTMX or by the `open=<rank>` link without JavaScript, paged
inside the panel. All six plan slices are done. No new route, migration or dependency, and no
JavaScript or CI change.

## Files Changed

- `src/spend_tracker/domain/thresholds.py`, `domain/reports.py`: two constants, `Mover`, `movers`.
- `src/spend_tracker/db/repositories/reports.py`: category filter on `top_merchants`;
  `spend_by_merchant`, `biggest_purchases`, `merchant_transactions`.
- `src/spend_tracker/services/reporting.py`: shared scope, new report fields, `merchant_panel`.
- `src/spend_tracker/web/routes/reporting.py`: `open` and `page`, fragment branch,
  `Links.merchant` and `Links.see_all`.
- `src/spend_tracker/web/templates/reporting/`: new `_top_merchants.html`, `_merchant.html`,
  `_what_changed.html`, `_biggest.html`; changed `index.html`, `_breakdown.html`.
- `tests/unit/test_reports_domain.py`, `tests/unit/test_reporting_service.py`.
- `tests/integration/test_reporting_routes.py`, `test_reporting_browser.py` (panel paging; long
  name at 390, 1024 and 1440 px), `test_hidden_equivalence.py`, new
  `test_reporting_performance.py`.
- `tests/screens/test_screens.py`: Reporting screens use the busy-month seed with `?open=1`.
- `tests/acceptance/test_f12_reporting_reports.py` (skip decorators removed only),
  `factory/backlog/acceptance.toml`.
- `README.md`, `CHANGELOG.md`.

## Validation Evidence

First `factory/validate all`: FAIL (3/5). `lint` failed on ruff formatting of
`db/repositories/reports.py`. `test` had 3053 passed, 1 failed, 16 skipped: `Links.merchant` put
`category` after `open` and `page`, not before as the plan writes the address. `typecheck`,
`build` and `screens` (21 passed) passed. Both failures were fixed.

Second `factory/validate all`: PASS (5/5).

| Command | Result |
|---|---|
| `factory/validate lint` (part of `all`) | PASS; 4 import contracts kept, hygiene clean |
| `factory/validate typecheck` | PASS; no issues in 292 source files |
| `factory/validate build` | PASS |
| `factory/validate test` | PASS; 3058 passed, 16 skipped |
| `factory/validate screens` | PASS; 21 passed |

The skips are Docker and installer tests, which were not run here. The last listed are
`test_f11_proxmox_update.py`; none belongs to this task.

`factory/screens/reporting.png` and `reporting-phone.png` were looked at (1440 and 390 px, light).
There is no Reporting mockup. Dark mode has no screenshot; the existing browser test draws the
page in dark mode at 390 and 1440 px.

## Acceptance Tests Enabled

| ID | Test (`tests/acceptance/test_f12_reporting_reports.py`) |
|---|---|
| AT-177 | `test_f12_what_changed_lists_the_merchants_that_rose` |
| AT-178 | `test_f12_what_changed_is_hidden_with_nothing_to_compare` |
| AT-179 | `test_f12_biggest_purchases_start_with_the_largest` |
| AT-180 | `test_f12_a_top_merchant_opens_to_its_transactions` |
| AT-181 | `test_f12_pressing_a_top_merchant_lists_its_transactions` |
| AT-182 | `test_f12_see_all_transactions_keeps_the_timeframe_and_category` |

## Assumptions and Follow-ups

- `MerchantPanel` has one field more than the plan lists, `category_id` (logged in decisions).
- Follow-up for QA or the milestone review: as the plan specifies, `New` shows whenever the
  previous spend is 0 or less. A merchant with only a refund in the current timeframe therefore
  appears under Spending down marked `New` (seen on the screenshot, `ONLINE MARKETPLACE`).

## Standards Additions

- Test ids: `report-merchant-row`, `report-merchant-name`, `report-merchant-spend`,
  `report-merchant-count`, `report-transaction-row`, `mover-up-row`, `mover-down-row`,
  `mover-name`, `mover-new`, `mover-before`, `mover-now`, `mover-change`, `biggest-row`,
  `see-all-transactions`.
- Query parameters `open` (merchant rank) and `page` on `/reporting`; HTMX target ids
  `report-merchant-<rank>`; merchant names never appear in an address.
- Thresholds `REPORT_MOVERS_SHOWN` and `BIGGEST_PURCHASES_SHOWN`.
