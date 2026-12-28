# QA Review — T053: Report top merchants, what changed and biggest purchases

Task: T053
Run: RUN-2026-12-28-T053-QA
Date: 2026-12-28
Base commit: 41b39f7bec99e2ec77be8303a692e3c32b77897d

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun and passed 5/5: lint, typecheck (292 files), build, test (3058 passed, 16 skipped) and screens (21 passed). The listed skips are installer tests that need Docker; they were not run, and no criterion of this task depends on them.

## Acceptance Criteria Review

| # | Criterion (plan) | Result | Evidence |
|---|---|---|---|
| 1 | Top merchants: up to 10, positive spend, ties by name, rank, spend, count | Met | `top_merchants` query (`having spend > 0`, `spend desc, merchant`); `_top_merchants.html`; unit ranking test, singular-count route test, AT-180 |
| 2 | Closed `<details>`, loaded by HTMX; fragment only; `open=<rank>` without JavaScript | Met | `routes/reporting.py` fragment branch; `hx-trigger="toggle once"`; AT-181 and the route tests for fragment and full page |
| 3 | Purchases and refunds, newest first, paged and clamped; no merchant name in an address | Met | `merchant_transactions`, `_panel`; route tests for paging, unusable `open` values and hrefs; browser test pages inside the panel |
| 4 | What changed: five each way, `New`, absent with nothing to compare, empty-half text | Met | `domain.reports.movers`, `_movers`, `_what_changed.html`; AT-177, AT-178; unit tests. See spec question S1 |
| 5 | Biggest purchases: 10 purchases by amount, date, id | Met | `biggest_purchases`; order unit test; AT-179 |
| 6 | Sections absent with their heading when empty; empty timeframe unchanged | Met | `index.html` conditions; refunds-only route test |
| 7 | `see-all-transactions` keeps timeframe and category | Met | `Links.see_all`; AT-182; route test for month, range and All time |
| 8 | All time, about 20,000 transactions, under 1 second | Met | `test_reporting_performance.py` passed, all categories and one |
| 9 | 1440 and 390 px, light and dark, no inline script or `style=` | Met | `reporting.png` and `reporting-phone.png` read (light); browser tests at 390, 1024 and 1440 px, and in dark at 390 and 1440 px; no inline script or `style=` in the new templates |

Screens: the task has no Reporting mockup. The screenshots were compared with design standard section 8 and the Top merchants card of `dashboard.png`. Cards, type, bars, pills and token colours match, and phones show one column with lists. Dark mode was not inspected by eye, as no screenshot exists. It rests on the browser test (renders, fits, no console errors) and on the templates using only token colours.

Contract: the only acceptance-test change is the removal of six `skip` decorators. `acceptance.toml` enables AT-177 to AT-182. No file under `.github/`, `tests/support/` or `tests/fakes/` changed.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `New` on a merchant with no spend in either timeframe (`domain/reports.py:73`) | Spec question, non-blocking (S1). The behaviour is real (visible as `ONLINE MARKETPLACE` on the screenshot), and it is what ADR-014, the task criteria and the plan say. Decision logged. |
| 2 | `_panel` picks the merchant by rank, so a stale page can list another's transactions (`services/reporting.py:370`) | Spec question, non-blocking (S2). Confirmed by reading the code; ADR-014 keeps names out of addresses and accepts a moving `open=N`. It needs a change elsewhere while the page is open. Decision logged. |
| 3 | Without JavaScript, the opened merchant reloads off screen (`_top_merchants.html:26`) | Confirmed, Low (N1). |
| 4 | Keyboard focus is lost after paging inside the panel (`_merchant.html:24`) | Confirmed by reading the code, not run: the page links have no `id`, so htmx cannot restore focus to their replacements. Low (N2). |

## Issues

Blocking: none.

### Spec questions (non-blocking)

- **S1, `New` for refund-only merchants** (`src/spend_tracker/domain/reports.py:73`). Bought in September, refunded in November, nothing in October: November shows the merchant under Spending down with `New` ($0.00 to −$20.00), and December under Spending up with `New` (−$20.00 to $0.00). Resolution: keep as recorded. It doesn't block because it follows the recorded definition and needs a refund-only merchant.
- **S2, rank on a stale page** (`src/spend_tracker/services/reporting.py:370`). After an import or edit in another tab, opening or paging a row can list the merchant now at that rank, under the old name. The reload message appears only when the rank no longer exists. Resolution: keep as recorded. It doesn't block because it is outside normal single-user use, and a reload corrects it.

### Non-blocking

- **N1 (Low)** `_top_merchants.html:26`, `Links.merchant`: without JavaScript, `Show transactions` and the panel's page links reload at the top of the page. An anchor to `report-merchant-<rank>` on those links would fix it. Doesn't block: the merchant is open and its list is correct.
- **N2 (Low)** `_merchant.html:24`: after paging in the panel, keyboard focus is no longer on a page link. Giving the links stable ids, or focusing the panel after the swap, would fix it. Doesn't block: every link stays reachable by Tab.
- **N3 (Low)** `_breakdown.html:9`: `lg:max-xl:flex-col` also applies when the Breakdown spans all 12 columns (no top merchants), so the doughnut stacks though there is room beside the table. Doesn't block: cosmetic, in a rare case.

### Follow-ups

One candidate follow-up task, "Reporting merchant list polish":

- Anchor the no-JavaScript links to the opened merchant (N1).
- Keep keyboard focus after paging in the panel (N2).
- Stack the doughnut only when the Breakdown shares its row (N3).
- For the milestone review to decide: show `New` only when the current spend is above 0 (S1). This changes the definition in ADR-014.

## Test Coverage Review

- Criteria 1 to 8 each have tests that would fail without the change, at unit, route, browser or acceptance level.
- Hidden rows: the equivalence test now opens rank 1 and asserts that top merchants, biggest purchases, movers and the opened rows are not empty before comparing.
- No new or changed test defines a stand-in of an internal interface. `_no_app_factory` in the browser test was not added by this task.
- No earlier assertion was removed or weakened.
- Small gap (Low, doesn't block): no test asserts the text `Nothing rose` or `Nothing fell`; the template was checked by reading it.
