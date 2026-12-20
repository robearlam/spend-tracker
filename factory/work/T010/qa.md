# QA Review: T010 Monthly dashboard

Task: T010
Run: RUN-2026-12-21-T010-QA
Base commit: f886bf8bccd0beb5f8a760738026dc2337a85721

## Verdict

Pass With Minor Issues

No blocking issues. I reran `factory/validate all` and it passed:
- lint, typecheck and build pass.
- test: 1062 passed and 42 skipped. The skips are later tasks' pending acceptance tests, plus the Docker and F10 tests.
- screens: 14 passed and 5 skipped. The skips are the pending review and insights screens.

The built `dashboard`, `dashboard-phone` and `dashboard-empty` screens match their mockups, apart from the M2 widgets. Two of the correctness-pass findings are spec questions, resolved in the decision log. Two are minor confirmed issues, one is a Low hardening note, and one is rejected.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-003, AT-019 and AT-044 enabled (only the skip deleted) and passing | Met | The `git diff` of the three acceptance modules removes only the three `@pytest.mark.skip` lines. It also removes `import pytest` from `test_f02_import.py` and `test_f06_dashboard.py`, because that import became unused and ruff F401 would fail lint. No assertion, input, expected text or docstring changed. `acceptance.toml` sets `enabled = true` for exactly these three. All three pass in `factory/validate test`. |
| Dashboard matches `dashboard.png`, `dashboard-empty.png` and `dashboard-phone.png` (apart from M2 widgets); the three screens are DELIVERED | Met | I read each `factory/screens/*.png` beside its mockup. **Desktop:** header with the month picker, four stat cards with amber ▲ chips, then "Spend by category" (doughnut with total and "7 categories", Category/Spend/Share table, a negative "Other −$3.01" with `—`) at 7/12 beside "Top merchants" (rank, name, `N×`, amount, teal bars). Below them, "Spend over time" (stacked bars with the selected month outlined and a 6-entry legend), then the Transactions card (search, category select, 8 rows, a muted repayment row with "Repayment · not counted", "Showing 8 of 10", "View all transactions →"). **Phone:** picker, then the total card with both changes under a divider, category list (top 5 and "Show all 8 categories"), spend over time with one-letter months, merchants (top 5, no bars, "Show top 8"), 4 transaction cards and search only. **Empty:** the welcome card and four dashed slots, identical to the mockup. **Known gaps:** the review callout, Budgets card and column, and the nav review badge are M2. The legend uses full names, and the seed data is smaller. No clear mismatch. |
| Unit tests: month boundaries (31 January, 1 March, leap day), purchase and refund in one category, negative category totals, repayments excluded, statement spanning two months, 12-month average with fewer than 12 months | Met | All in `tests/unit/test_reports_service.py`: `test_month_ends_split_between_their_own_months`, `test_a_leap_day_counts_in_february_and_the_first_of_march_starts_march`, `test_refunds_net_against_purchases_and_repayments_never_count`, `test_a_category_whose_refunds_exceed_its_purchases_totals_negative`, `test_a_statement_spanning_two_months_is_split_between_them` and `test_the_average_of_three_months_of_data_uses_only_those_months`. The domain helpers are covered in `test_reports_domain.py` and `test_months.py`. |
| About 20,000 transactions respond in under 1 s | Met | `tests/integration/test_dashboard_performance.py` inserts 20,000 rows over 2016-12 to 2026-11, warms up, then times `GET /dashboard?month=2026-11` against a 1.0 s budget. It passes. The queries use raw-column range predicates, as the plan requires; `strftime` appears only in SELECT and GROUP BY. |
| No inline script or `style=`; no console errors in a browser test | Met | Route tests `test_the_page_has_no_inline_styles_or_scripts` (with data) and `test_the_empty_dashboard_has_no_inline_styles_or_scripts` check the HTML. Browser test `test_both_charts_are_drawn_without_console_errors_and_the_bars_have_width` records `console` errors and `pageerror`, waits for both `[data-chart-ready]` and checks a merchant bar's width. Widths are set through the CSSOM in `app.js`, and chart data comes from `data-chart`. `tojson` escapes `'`, `<`, `>` and `&`, so user-named categories can't break out of the single-quoted attribute. |
| Amounts and dates use the account's currency and date format | Met | AT-003 shows `£54.20` on both pages. `test_amounts_use_the_accounts_currency` checks the GBP total and the chart tooltip strings. Dates go through the `date` filter inside `<time datetime>`. |
| `factory/validate all` passes | Met | Reproduced, 5/5. |

**Plan conformance.**
- The layering (route, service, repository and domain), dataclasses, testid contract, HTMX fragment rule (`HX-Request` plus `HX-Target: dashboard-transactions`), month clamping shared with Transactions through `clamp_month`, thresholds, chart JSON shapes, `percent` filter, `{% block scripts %}`, M2 template slots and driver all match the plan. There is no schema change.
- `services/transactions._resolve_month` has the same behaviour as before, and its T006 tests still pass.
- `.github/` is untouched.

**Contract check.** The only earlier acceptance files touched are the three above. There, only the decorator and the unused-import lines changed, so no active assertion is weakened. No new or changed acceptance test defines a stand-in of an internal interface.

## Correctness Pass Findings

1. **`services/reports.py:257`: share over 100% when another category is net negative. Spec question, non-blocking.**
   - The behaviour is real. For example, Groceries $54.20 and Shopping −$15.00 give a total of $39.20 and a Groceries share of 138.3%. The unit test asserts this on purpose.
   - It is what plan decision 4 chose: share only when the category and the total are both positive, against the month's total. The PRD doesn't define the denominator. The design standard only says negative totals are excluded from the doughnut and shown in the table.
   - It is not a Build defect. The table can disagree with the doughnut's visual proportions, so switching to share of positive spend is listed as a follow-up.
   - Resolution logged with `factory-state decision add`.
2. **`services/reports.py:193`: clamped stacked bars. Spec question, non-blocking.** Plan criterion 6 and decision 6 say negative month-category values are clamped to 0, which matches the design standard's charts rule. The signed figures stay in the Total card and the table. Resolution logged.
3. **`macros/stat_card.html:8`: a chip can read `▲ 0.0%`. Confirmed, Low, non-blocking.**
   - `_change` hides the percentage only when the change is exactly 0. A change under 0.05% of the baseline (for example +$0.40 on $1,000.00) rounds to 0 tenths but still shows an arrow chip.
   - It is an edge case outside normal use, and the figure is still correct. Issue 1.
4. **`dashboard/_transactions.html:33` and `index.html:72,95,104`: hard-coded phone row limits. Confirmed, Low, non-blocking.**
   - `PHONE_LIST_SHOWN = 5` was added to `thresholds.py` but is never used.
   - The templates hard-code `5` in the row classes and in the "Show top 5" label, and `4` for the phone transaction rows.
   - This is a cleanup only; the behaviour matches the mockup. Issue 2.
5. **`web/routes/dashboard.py:73`: no `Vary` header. Low hardening note, non-blocking; not reproducible as a user-visible defect.**
   - The fragment is returned only when `HX-Target: dashboard-transactions` is also sent.
   - htmx history-restore requests don't send `HX-Target`, so after `hx-push-url` a reload or back navigation gets the full page.
   - Dynamic responses without validators aren't heuristically cached.
   - Adding `Vary: HX-Request, HX-Target` is cheap hardening. Issue 2.
6. **`static/js/charts.js:120`: one-letter month ticks on phones. Rejected.** `dashboard-phone.png` uses exactly these one-letter labels (`D J F M A M J J A S O N`), and the visually hidden table gives full month names as the text equivalent.

The `factory/decisions.md` modification left uncommitted by Build is the managed decision log. It is not a Build defect, as noted in the carry-forward.

## Issues

No blocking issues.

1. **Low, non-blocking: a near-zero change shows `▲ 0.0%` / `▼ 0.0%`** (`src/spend_tracker/services/reports.py:155-161`, `src/spend_tracker/web/templates/macros/stat_card.html:5-10`). The fix is to hide the chip when `percent_tenths` rounds to 0. It doesn't block because it is an edge case outside normal use and the amount shown is correct.
2. **Low, non-blocking: cleanups.**
   - `PHONE_LIST_SHOWN` is unused, and the templates hard-code `5`/`4` and the "Show top 5" label.
   - The dashboard route sets no `Vary: HX-Request, HX-Target` header.

   Neither changes behaviour in normal use.
3. **Medium, non-blocking (spec question, already resolved): category Share against a signed total can pass 100%** when another category is net negative, and then disagrees with the doughnut. It doesn't block because it is plan decision 4 as designed and tested. See the decision log.

**Follow-ups (one candidate task): "Dashboard polish".**
- Decide whether the Share column should be the share of positive spend, so it sums to 100% and matches the doughnut.
- Hide the change chip when the percentage rounds to 0.0.
- Pass `PHONE_LIST_SHOWN` into the templates instead of literals, and name the phone transaction count as a threshold.
- Add `Vary: HX-Request, HX-Target` to `/dashboard`.

This fits naturally into T011 or T012, which touch the dashboard next.

## Test Coverage Review

Each refined criterion has a test that would fail without the change:
- **Month resolution:** `test_months.py`, the service tests, and the route tests for default, fallback, picker ends and nav carry-over.
- **Spend rule:** service tests for boundaries, netting, negatives, repayments, spanning statements and edited effective values.
- **Stat cards:** domain rounding and window tests, service change and average tests (gap months, 12-month cap, negative baseline), and route tests for chip text and colour classes and "No earlier months".
- **Category table and doughnut:** ordering, shares, negatives and `chart_categories`.
- **Merchants:** netting, non-positive excluded, limit 10, `data-percent`, and the count outside the name.
- **Spend over time:** 12 months, top 5 plus others, clamping, and the JSON shape in `test_charts_data.py`.
- **Transactions card:** 8 rows, counts including repayments, tags and green refund, filters affecting only the card, the HTMX fragment against another target, and the View-all link.
- **States:** empty account and empty month in range.
- **M2 slots:** absence of "need review" and "Budgets".
- **CSP:** the route and browser tests above.
- **Phone toggles and HTMX filtering:** the Playwright tests in `test_dashboard_browser.py`.
- **Performance:** the 20,000-row test.

Gaps and limits:
- No test covers the near-zero chip (Issue 1). That fits the behaviour being an edge case.
- The 768-1023 px single-column layout has no automated check. The template uses `lg:grid-cols-12` and `md:grid-cols-2`, which gives one column for the cards below 1024 px.
- The integration tests seed rows through `tests/support/rows.py` (bulk ORM insert). The standard allows this outside acceptance tests, and no acceptance test uses it.
- I couldn't separately confirm that the browser tests ran in this run, because I didn't inspect the per-test output. The full run reported no browser skips among the skip reasons shown, and the screens run, which needs a browser, did run and pass.

Checks not run: none.
