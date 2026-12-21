# Task Plan — T022: Subscriptions audit, price rises and the ranked page

Task: T022
Run: RUN-2026-12-21-T022-PLAN
Date: 2026-12-21

## Goal

The Insights page lists every recurring payment with its monthly and yearly cost and the total, calls out several recurring payments in one category, flags new subscriptions, and reports price rises on recurring payments. All rules now share one ranked list: biggest saving first, entries without a saving last, and the total at the top equals the sum of the listed savings.

## Acceptance Criteria

- AT-062 (`test_f07_subscriptions_audit_lists_recurring_payments_with_totals`), AT-063 (`test_f07_several_recurring_payments_in_one_category_are_called_out`), AT-064 (`test_f07_price_rise_on_a_recurring_payment`) and AT-070 (`test_f07_recommendations_are_ranked_by_annual_saving_with_a_total`) are enabled by deleting their `@pytest.mark.skip` decorators only. Assertions are untouched. `test_f07_dismissed_subscription_returns_only_when_its_price_changes` and the budget tests stay pending (T024, T023). Leave the `PENDING_RULES` constant in place even if unused (deleting it is not needed).
- Recurring payment: a merchant charged (a purchase) in at least 3 of the 4 calendar months ending at the selected month, with those charges within 10% of each other, and a charge in the selected month itself. A subscription that stopped (no charge in the selected month) is not listed.
- Tolerance: the charges in a group lie between the lowest amount and the lowest plus 10% of it rounded half-up to the cent. 16.99 with 18.68 and 18.69 is similar; 16.99 with 18.70 is not.
- The audit is one ranked entry with no saving. Title `N recurring payments cost $X/month` (singular `1 recurring payment costs`), detail `$Y/year in total · MERCHANT, MERCHANT`. Netflix $16.99 + Spotify $13.99 give `$30.98/month` and `$371.76/year`.
- A subscription's monthly cost is its selected-month charge; annual = monthly x 12 exactly (integer arithmetic).
- Category call-out: two or more recurring payments whose category is the same non-Other category give one entry `You have 3 recurring payments in Subscriptions costing $515.76/year`, saving = that annual total. One recurring payment in a category gives none.
- `New this quarter`: a recurring payment whose first-ever purchase falls in the selected month or the 2 months before it is tagged in the Recurring card. Unless it is already in a category call-out, it also gets its own entry `<MERCHANT> is new this quarter: $X/month` with saving = its annual cost. Its first charge in the month 3 back from the selected one is not new.
- Price rise: a merchant that was recurring (3 of 4 months within tolerance, ending at the previous charge) whose charge then went up, with the rise inside the 12 months ending at the selected month and the selected month's charge still above the old level, gives `<MERCHANT> went up $2.00/month` with saving = increase x 12 (`$24/year`). A rise 13 months back is not reported.
- The subscriptions audit, call-outs, new notes and price rises run for any selected month, even with under 3 months of data (they only fire when 3 charges exist). The existing "Import at least 3 months of statements for recommendations" note still shows when `enough_history` is false.
- The page has a Recurring payments card (merchant, category, last charged, monthly, per year, `New this quarter` tag, price-rise percent chip, totals `N recurring payments`, `$X/month`, `$Y/year`) and a Price rises in the last 12 months card (merchant, when, before, now, change %, extra per year). Each empty card says so in one muted line. Each recurring row is `data-testid="subscription-row"` and holds the merchant, monthly and annual cost.
- Performance: the Insights page for a database with 5,000 transactions answers in under one second (warm).
- Unit tests as listed in the Test Plan. `factory/validate all` passes.

## Design

UI, matching `factory/design/screens/insights.png` and `insights-phone.png` (read them before building).

- Ranked Recommendations list (existing `_recommendation.html`): new entries use `data-kind` `subscriptions` or `price_rise`. No template change is needed for them because title and detail come from `insight_text`. The audit, call-out and new entries link the charges behind them through the existing transactions details list.
- Two new cards after the "Above your usual" grid. They render whenever `report.has_any_transactions`, outside the `enough_history` gate. Create `templates/insights/_recurring.html` and `templates/insights/_price_rises.html`, included from `index.html` after the above-usual grid.
  - Recurring card: heading `Recurring payments`, right-hand muted `Charged roughly monthly · cancel what you don't use`. One markup for both widths. Each row is a list item laid out as a grid, with a column header line hidden under 768 px (`max-md:hidden`) and the amounts wrapping under the merchant on phones. Merchant in `font-mono`, category as a `cat-dot cat-N` pill, last charged through the `date` filter, amounts through `money`. A footer row shows `N recurring payments` with `$X/month` and `$Y/year`. Phone: totals line goes on top of the list (use `order` utilities or render the totals above on `max-md`, one element, no duplicate testids). `New this quarter` is a small info tag; a price rise shows an amber `▲ 12%` chip, as in the mockup.
  - Price rises card: heading `Price rises in the last 12 months`; table style as the mockup; `Extra per year` as `+$24.00` (plus sign, full money). Empty text: `No price rises in the last 12 months.`
  - Recurring empty text: `No recurring payments found.`
  - Cards use the existing `panel` class string from `index.html`; pass it with `{% set %}` before the include (includes share context).
- Colours from tokens only, no inline styles, no `|safe`.

Data (no schema change, no migration):

- `domain/thresholds.py`: the `SUBSCRIPTION_*` constants already exist. Add `PRICE_RISE_WINDOW_MONTHS = 12` (PRD F7: price rises in the last 12 months). Annual figures use `* 12`, as the creep rule does.
- `domain/recurring.py` (pure; extend):
  - `@dataclass(frozen=True, slots=True) class Charge`: `id`, `date`, `description`, `amount_minor`, `category_id`.
  - `monthly_charges(charges) -> dict[str, Charge]`: month `YYYY-MM` to that month's largest purchase (ties: lowest id).
  - `within_band(low_minor, high_minor, percent) -> bool`: `low <= high` and `high - low <= half_up(low * percent / 100)`. Pure integer arithmetic: `(2 * low * percent + 100) // 200`.
  - `recurring_run(by_month, months) -> list[Charge] | None`: `months` is the 4-month window (oldest first). For each charge in the window as the anchor (lowest) collect the window charges inside its band; keep the largest group, ties by latest last month then lowest anchor; return it (oldest first) when it has at least `SUBSCRIPTION_MIN_MONTHS` members, else None.
  - `@dataclass Subscription`: `merchant`, `category_id`, `monthly_minor`, `annual_minor`, `last_date`, `latest: Charge`, `is_new: bool`. `find_subscription(merchant, charges, selected, first_ever) -> Subscription | None`: needs a charge in `selected` and a run; `monthly` = the selected month's charge; `is_new` = `first_ever` is on or after the first day of `shift_month(selected, -(SUBSCRIPTION_NEW_MONTHS - 1))`.
  - `@dataclass PriceRise`: `merchant`, `month` (of the rise), `before_minor`, `now_minor`, `increase_minor`, `percent` (via existing `percent_change`), `charges` (the charge before and after). `find_price_rise(merchant, charges, selected) -> PriceRise | None`: scan the months of the 12-month window newest first; for month j with a charge, p = the latest charged month before j and no more than `SUBSCRIPTION_WINDOW_MONTHS` months earlier; a rise when `amount[j] > amount[p]` and `recurring_run` over the 4 months ending at p exists and includes p's charge. Take the newest such j. Report only when the selected month's amount is still above `amount[p]`. `increase = amount[j] - amount[p]`.
  - `shift_month`/`month_bounds` come from `domain/months.py` (pure).
- `domain/insights.py`: add `subscriptions_recommendations(subs) -> list[Recommendation]` (audit with `saving_minor=None`, key `audit`; category call-outs, key `category:<id>`; new entries, key `new:<merchant>`) and `price_rise_recommendation(rise)` (kind `PRICE_RISE`, key merchant). Titles are templates with `{name}` placeholders and `amounts`, like the existing rules (use `_literal` for merchant and category names). Counts are written into the text, not as amounts. Callout needs the category name, so pass `category_names: Mapping[int, str]` and `other_ids`.
  - Audit: title `"{count} recurring payments cost {monthly}/month"` (full money, not compact); detail `"{annual}/year in total · NAME, NAME"`; amounts `monthly`, `annual`.
  - Call-out title: `You have {n} recurring payments in {category} costing {annual}/year`; saving = annual.
  - Price rise title: `{merchant} went up {increase}/month` (full money: `$2.00`); detail `{before} to {now} a month`; amounts also hold `saving` = increase x 12; saving shown via `compact_money`, giving `$24/year`.
- `db/repositories/insights.py`: add
  - `recurring_candidate_charges(session, first, after, selected_first) -> list[ChargeRow]`: purchases in `[first, after)` for merchants that have a purchase in the selected month (`merchant IN (SELECT merchant ... month)`), with id, date, original description, amount, category_id, merchant, ordered by date, id. `first` is `PRICE_RISE_WINDOW_MONTHS - 1 + 2 * SUBSCRIPTION_WINDOW_MONTHS` months before the selected month, which covers the window plus the earlier run.
  - `first_purchase_dates(session, selected_first, after) -> dict[str, date]`: `min(date)` per merchant over all purchases up to `after`, restricted to merchants charged in the selected month.
- `services/insights.py`: add `SubscriptionLine` (merchant, category name, colour index, last charged, monthly, annual, is_new, rise percent or None) and `PriceRiseLine` (merchant, month, before, now, percent, extra per year) dataclasses; `InsightsReport` gains `subscriptions`, `subscriptions_monthly_minor`, `subscriptions_annual_minor`, `price_rises` (all with empty defaults in `_empty_report`). Add `_subscription_items(session, selected)` returning items plus the two line lists. Call it outside the `ready` branch (remove the "Rules that need subscriptions" comment accordingly; the budgets comment stays).
- `web/routes/insights.py`: no change expected (context already passes `report`, `currency`, `date_format`).
- `tests/support/site.py`: nothing for the delivered tests. Add nothing for dismiss (T024). Do add `data-testid="subscription-row"` in the template only.

## Approach

Keep the domain/service split T020 and T021 established: pure rules in `domain/recurring.py` and `domain/insights.py`, SQL in the insights repository, assembly in `services/insights.py`, formatting in templates through the existing filters.

One SQL query fetches only the candidate merchants' purchases (those billed in the selected month) over a 19-month lookback, and a second returns their first-ever date, so the 5,000-row case stays cheap; grouping by merchant and month is done in Python on that small set.

The audit, call-out and new entries are separate recommendations so the audit itself never carries a saving and nothing is counted twice: a new subscription inside a call-out category is tagged in the card but has no second entry. "Other" is never called out as a category. Price-rise entries are separate from the audit; a subscription that has risen is listed at its current price.

Rank and total reuse `rank` and `total_saving` unchanged; keys are unique per kind (`audit`, `category:<id>`, `new:<merchant>`, merchant), so the service's `by_key` lookup still works.

Why not reuse `similar_amount` directly: it is relative to the second argument and exact, so 18.69 would be outside 16.99 + 10%. The task's boundary (18.69 inside, 18.70 outside) needs the cent-rounded band, so a small `within_band` helper sits beside it. T019's `percent_change` and `group_by_month` stay as they are.

## Slices

1. Thresholds and domain: add `PRICE_RISE_WINDOW_MONTHS`; in `domain/recurring.py` add `Charge`, `monthly_charges`, `within_band`, `recurring_run`, `find_subscription`, `find_price_rise`; unit tests first.
2. Recommendation builders in `domain/insights.py` (audit, call-out, new, price rise) with unit tests, including a mixed ranking.
3. Repository queries `recurring_candidate_charges` and `first_purchase_dates`.
4. Service wiring in `services/insights.py`: build subscriptions, lines, items; extend `InsightsReport`; service unit tests with the `db_session` fixture.
5. Templates: `_recurring.html`, `_price_rises.html`, include them in `index.html`; check against both mockups.
6. Delete the four skip decorators (AT-062, 063, 064, 070); run the acceptance module.
7. Performance test with 5,000 rows; `factory/validate all` and `factory/validate screens`.

## Test Plan

Unit, `tests/unit/test_recurring.py` (extend) and `tests/unit/test_insights_domain.py` (extend), table-driven:

- 3 of 4 months recurring; 2 of 4 not; charge in selected month required (a stopped subscription is not listed).
- Band boundary: 16.99 with 18.68 and 18.69 similar, 18.70 not; the three-month clusters pick the largest group; a different price in the fourth month does not break the 3-of-4 run.
- `New this quarter` at the boundary: first-ever charge in the month 2 before the selected one is new, 3 before is not.
- Category call-out only at 2 or more; "Other" never called out; singular and plural audit title.
- Annual arithmetic to the cent: 16.99 + 13.99 = 30.98 and 371.76; 16.99 + 13.99 + 12.00 = 515.76 (the PRD arithmetic).
- Price rise inside the window (rise 11 months back) and outside (13 months back); 16.99 for 6 months then 18.99 gives increase 200 and saving 2,400; a drop back to the old price gives none; not recurring before the rise gives none.
- Ranking: a mixed list from every rule (creep, small purchases, risers, fees, audit with no saving, call-out, price rise) is ordered by saving with the audit last, and `total_saving` equals the sum of the listed savings.

Service, `tests/unit/test_insights_service.py` (extend): report holds the audit, subscription lines with totals and price rise lines; with one month of data the history note shows and no audit appears; a new subscription in a call-out category has no separate entry.

Acceptance (enabled): AT-062 (audit and totals), AT-063 (call-out), AT-064 (`went up $2.00/month`, `$24/year`), AT-070 (sorted savings, headline total equals the sum, creep before small purchases before price rise).

Integration: `tests/integration/test_insights_routes.py` (extend): unauthenticated redirect stays; page shows `subscription-row` elements with the merchant, monthly and annual cost, and the price rise card. New `tests/integration/test_insights_performance.py` following `test_dashboard_performance.py`: 5,000 rows via `insert_rows` over a year, a few merchants billed monthly, warm GET `/insights?month=2026-11` returns 200 in under 1 second.

Screens: run `factory/validate screens` and compare `insights.png` and `insights-phone.png` output for the two new cards.

## Risks

- Large change surface in `services/insights.py`; keep the subscription assembly in its own function so the T023 budgets step can add beside it.
- A merchant with natural price wobble (any positive rise) would be reported as a price rise each time. PRD says "went up", so any increase counts; a threshold can come later.
- The mockup shows the recurring and price rise tables with budgets beside the above-usual card; budgets arrive with T023, so the above-usual card stays in its current grid cell.
- AT-070 must not pick up extra entries: the diner series (150/250/290) has at most 2 charges within the band in the window, so it is not recurring; the cafe has one month only.
- Merchant names come from the merchant column (not the description), so the audit text uses the merchant names stored by import.
- T024 will add the dismiss button into `subscription-row`; keep the row a single element holding merchant and both costs.

## Decisions

- Similarity is a cent-rounded 10% band above the lowest amount, not T019's `similar_amount` — the task's boundary (18.69 inside, 18.70 outside) only holds that way.
- A month's charge for a merchant is its largest purchase in that month; refunds and repayments are ignored — avoids a refund or a double charge distorting the monthly cost.
- A recurring payment must also be charged in the selected month, and its cost is that month's charge — the PRD says "stopped" subscriptions are not current costs, and a raised price shows the real current cost.
- The audit, call-outs, new notes and price rises run regardless of `enough_history` — T022's scope says they apply from the first month possible.
- The audit, call-outs and New-this-quarter notes are separate recommendation entries; only the audit has no saving, and a new subscription already inside a call-out gets no extra entry — nothing is counted twice.
- "Other" is not called out as a category — it is the catch-all for unmatched payments, not a theme the user chose.
- A price rise needs a prior recurring run, takes the newest rise inside the 12 months, requires the selected month to still be above the old level, with increase = new minus old — keeps one entry per merchant and matches `went up $2.00/month`.
- Recurring and price rise cards are not `recommendation` elements (like "Above your usual") — the ranked list already carries their entries, and the card rows carry `subscription-row` for T024.
- The dismiss acceptance test and `dismiss_subscription` stay pending for T024.
- Candidate query looks back 19 months (12-month window plus two 4-month runs less overlap) — enough to see the run before the oldest allowed rise without loading all history.
