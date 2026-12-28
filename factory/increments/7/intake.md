# Change Intake — Increment 7

PRD: factory/prds/007-spend-tracker-reporting-fixes.md
Date: 2026-12-28

## Summary <!-- required -->

Two fixes to what is built. First, every static file address in every template gains `?v=<running version>` (URL-encoded), so an upgrade can't leave a browser using the previous version's scripts and styles. A browser test must also fail if the "Spend over time" chart draws no bars. Second, Reporting's "What changed" panel lists only regular merchants (a purchase in at least three different calendar months of the 12 ending with the chosen timeframe's end month). It loses the `New` marker, is headed `Changes in regular spending`, and says `No changes in your regular spending` when there is something to compare but no regular merchant changed. There are no new features, no migration and no stack change.

## Behaviour Changes <!-- required -->

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| "every reference to a static file carries the running version as a query parameter, `?v=<version>`" | None. No acceptance test matches a static address exactly. The favicon test (`test_f01_favicon.py`) requests whatever address the page names, so it should pass unedited | New tests for the PRD's "How you'd know it works" examples under change 1 |
| "only **regular merchants** are listed" ... "A merchant that isn't regular is never listed, however much it rose or fell." | AT-177 (expects `EXAMPLE BISTRO`, one month only, among the risers) | November 2026: risen is `EXAMPLE DINER` up $120.00 ($100.00 to $220.00), then `EXAMPLE CAFE` up $10.00 ($50.00 to $60.00); `EXAMPLE BISTRO` and `WOOLWORTHS` aren't listed; nothing fell |
| "The `New` marker is removed: a merchant with three months of purchases isn't new." | AT-177 (asserts `bistro.new == "New"`) | The same test: no row is marked `New` |
| "The heading becomes `Changes in regular spending`, still followed by `from <previous timeframe>`." | AT-178 (looks the panel up by the text "What changed"; the PRD's "Acceptance tests affected" allows for this: "unless it looks the panel up by its heading text") | The same checks using the new heading: not shown for Year 2026, shown for November 2026, and after a December import `WOOLWORTHS` then `EXAMPLE DINER` lead the fallen list. Only the heading text changes |
| "When there is something to compare but no regular merchant changed, the panel shows `No changes in your regular spending` instead of the two lists." | None | New tests for September 2026 and October 2026 |

## New Behaviour <!-- required -->

No new features (the PRD says "None"). The changes need the following.

Static files:

- One template helper builds every `/static/` address with the URL-encoded `app_version`. It covers `base.html` (stylesheet, three icons, htmx, `app.js`), `dashboard/index.html` and `reporting/index.html` (Chart.js, `charts.js`).
- A test that fails if any template holds a `/static/` address that doesn't go through the helper.
- A way for a test to run the app as a chosen version (`0.3.0`, `0.3.1`, `0.2.2.dev22+gab3bb78`). Today `app_version` is a template global fixed when `web/templating.py` is imported.
- No `url(...)` or JavaScript `/static` path was found in the hand-written sources (`frontend/`, `web/static/js/`), so the PRD's assumed coverage of them needs no code today.
- A browser test on Reporting, Year 2026, that reads painted bars or drawn bar heights for August to November, not the page's data.

Regular spending:

- A named constant for the three months in `domain/thresholds.py`, with the 12 (`AVERAGE_MONTHS` is also 12 but means something else).
- A read of which merchants have purchases (not refunds, not repayments, not hidden) in three or more months of the window, across all categories.
- The filter applies before the five-per-side limit.
- A new empty state in the panel.
- The acceptance test driver (`tests/support/site.py`) reads the panel through `data-testid` attributes, so replacement tests may need it to read the empty message.
- A new or amended ADR: ADR-014 says What changed covers all merchants of either period and marks `New`.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f12_reporting_reports.py` — `ReportView.risen`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `ReportView.fallen`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `Mover.new`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `What changed`: superseded by the PRD
- `tests/acceptance/test_f07_insights_increase.py` — `new`: design keeps it working
- `tests/acceptance/test_f10_releases.py` — `get_version`: design keeps it working

## Conflicts <!-- required -->

- **When the panel is hidden.** The PRD says it "is still not shown at all when there is nothing to compare". Today that means no earlier data, or no spending in the chosen timeframe and no merchant changed (`services/reporting.py`, `_movers`). Once non-regular merchants are filtered out, the second condition would also hide the panel when only one-off merchants changed, where the PRD wants `No changes in your regular spending`. Reading chosen: keep the existing rule for "nothing to compare" and judge it on all merchants, before the regular filter.

## Assumptions <!-- required -->

- The PRD's own "(assumed)" items stand as written.
- "Within the 12 calendar months ending with the month the chosen timeframe ends in" means whole calendar months. For a week or custom range ending mid-month, purchases later in that month count towards being regular.
- The window is the same for the chosen and the previous timeframe. For a custom range longer than 12 months, a merchant regular only before the window isn't listed.
- "Regular" uses the merchant name as stored, so two spellings or suburbs that give different names are judged separately (changing name derivation is out of scope).
- Amounts stay purchases minus refunds, as today. "No spend" includes a timeframe with no transactions from that merchant in the chosen category.
- When only one list is empty, it still says `Nothing rose` or `Nothing fell`.
- AT-166 to AT-176 and AT-179 to AT-182 pass unedited, as the PRD requires.
- No packs: `factory/packs/` doesn't exist.

## Risks <!-- required -->

- AT-178's `"What changed" not in year.text` would pass without checking anything after the rename, and its second assertion would fail. Its replacement must use the new heading in both places.
- Removing the `mover-new` element makes a "not marked New" check through `Mover.new` always true. The replacement for AT-177 should check the panel's text too.
- `IncreaseMerchant.new` on Insights is a separate marker that stays; removing `New` from the panel must not touch it.
- A helper that reads the version at import time can't be tested at other versions.
- The bar-drawing test depends on Chart.js animation and canvas timing and could be flaky; it needs to wait for the drawn state.
- The regular-merchant read spans up to 12 months on every Reporting load. Reporting's under-1-second target with about 20,000 transactions (PRD 006) still applies.
- `tests/integration/test_setup.py` looks for `/static/js/app.js` as a substring, which still matches with `?v=`.
