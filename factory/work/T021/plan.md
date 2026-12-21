# Task Plan — T021: Category creep, frequent small purchases and biggest risers

Task: T021
Run: RUN-2026-12-21-T021-PLAN
Date: 2026-12-21

## Goal

With at least 3 months of data, the Insights page names the categories whose spend this month is well above their 12-month average (category creep, rule 1), the merchants the user buys from very often for small amounts (frequent small purchases, rule 4), and the merchants whose spend grew most (biggest risers, rule 6). Each one has an estimated annual saving and the transactions behind it, and joins T020's ranked list and total. The "Above your usual" card from the mockup shows the category creep results under the ranked list.

## Acceptance Criteria

PRD acceptance tests turned on: **AT-061** (`tests/acceptance/test_f07_insights.py::test_f07_category_creep`) and **AT-065** (`tests/acceptance/test_f07_insights.py::test_f07_frequent_small_purchases`). Only the `@pytest.mark.skip(reason=PENDING_RULES)` line above each of these two tests is deleted. Nothing else in the file changes, and the `PENDING_RULES` constant stays because other tests still use it. AT-070 (ranking) stays pending; T022 turns it on.

1. **Category creep** (runs only when `enough_history` is true, as T020 decides):
   - Window: the months from `domain.reports.average_window(selected, first_month)`, which are up to 12 calendar months before the selected month and none before the first month with any data. A month with no spend in the category counts as 0. A month whose category total is negative counts as 0.
   - `average_minor = divide_rounded(sum, len(window))`, `excess_minor = month_minor - average_minor`.
   - The category is flagged only when `month_minor > 0`, `average_minor > 0`, `excess_minor * 100 > average_minor * CREEP_PERCENT` (strictly more than 20%) and `excess_minor >= CREEP_MIN_MINOR` (at least $20.00).
   - Title: `<Category name> is {excess:compact} ({P}%) above your 12-month average`. `P` is the whole percent `divide_rounded(excess * 100, average)`. Example: `Eating Out & Takeaway is $90 (45%) above your 12-month average`.
   - Detail: `{month_total} this month · average {average}`, for example `$290.00 this month · average $200.00`.
   - Saving: `excess_minor * 12`, which shows as `$1,080/year`.
   - Linked transactions: the selected month's purchases and refunds in that category.
2. **Frequent small purchases** (runs only with enough history):
   - A merchant (the effective `Transaction.merchant`) qualifies when it has at least `SMALL_PURCHASE_MIN_COUNT` (8) purchases in the selected month with `amount_minor < SMALL_PURCHASE_MAX_MINOR`. A purchase of exactly $25.00 is not small. Refunds and repayments are never counted.
   - Title: `<N> purchases at <MERCHANT> this month ({month_total:compact})`. Detail: `Halving that would save about {saving:compact}/year`.
   - Saving: `month_total_minor * 6`, which is (total ÷ 2) × 12 and stays exact in hundredths. Example: `20 purchases at EXAMPLE CAFE this month ($110)` and `Halving that would save about $660/year`.
   - Linked transactions: the small purchases.
3. **Biggest risers** (runs only with enough history):
   - Merchant monthly spend (purchases minus refunds) uses the same window and average rule as creep.
   - `increase_minor = month_minor - average_minor`. A merchant counts only when `increase_minor >= RISER_MIN_INCREASE_MINOR` ($30.00) and it had positive spend in at least one month of the window.
   - Skipped before choosing: merchants with any selected-month purchase or refund in a category that has a creep recommendation, and merchants that have a small-purchases recommendation.
   - The top `RISER_COUNT` (3) by increase are kept, with ties broken by merchant name.
   - Title: `You spent {increase:compact} more at <MERCHANT> than your 12-month average`. Detail: `{month_total} this month · average {average}`.
   - Saving: `increase_minor * 12`.
   - Linked transactions: the merchant's purchases and refunds in the selected month.
4. All three rules add `Recommendation` values that T020's `rank`/`total_saving` order and sum. The page total includes them, and every recommendation keeps `data-testid="recommendation"` with its title, saving and a list of its transactions.
5. The "Above your usual" card (heading `Above your usual`, context `vs 12-month average`) appears below the Recommendations panel only when `enough_history` is true. It lists each creep category with its colour dot, title and detail. With none, it shows the muted line `No categories are above their usual this month.`
6. Under 3 months of data, none of the three rules run, and the existing test `test_f07_less_than_three_months_of_data_limits_the_recommendations` still passes.
7. Aggregates are computed in SQL: monthly totals per category and per merchant over the window plus the selected month (13 months). Only the selected month's purchase and refund rows are loaded.
8. The unit tests listed in the task pass (see the Test Plan), and so does an integration test that seeds the PRD figures. `factory/validate all` passes.

## Design

### UI (Insights page, `screens/insights.png`, "Above your usual" card)

- Order on the page: history note (T020), Potential saving panel (T020), Recommendations panel (T020, now also showing creep, small-purchase and riser items), then a new `<section>` grid `grid gap-6 lg:grid-cols-2`.
  - Its first cell is the "Above your usual" card.
  - The second cell is left for T023's Budgets card. Nothing is rendered there now.
  - The section renders only when `report.enough_history`.
- The card uses the same card classes as the existing `panel` in `insights/index.html`.
  - Head: `<h2>Above your usual</h2>`, with `vs 12-month average` in muted `text-sm` on the right.
  - Each row looks like the mockup's `.insight`: `rounded-md bg-ui-warning-soft p-4 flex gap-3`, the `trend-up` icon in a 32 px surface circle in `text-ui-warning`, the bold title, and the muted `text-sm` detail.
  - The category colour dot (`cat-N` class from `colour_index`, or the existing `category_tag` macro) goes before the title, because the design standard says a category always shows its colour.
  - Each row gets `data-testid="above-usual"`. It must NOT use `data-testid="recommendation"`, so that the test driver's recommendation list and ranking do not count creep twice.
- New template partial `templates/insights/_above_usual.html`, included from `insights/index.html`. Text goes through the `insight_text` filter, so the money uses the account currency.
- Small purchases and risers have no section in the mockup. They appear only in the ranked Recommendations list through the existing `_recommendation.html`, which needs no change.
- Phone: the grid collapses to one column. No other phone changes.
- No inline styles or scripts. Colours come only from tokens.

### HTTP routes

There are no new routes. `GET /insights?month=YYYY-MM` is unchanged, and `web/routes/insights.py` is not changed.

### Data model

No schema change and no Alembic revision. The new queries use the effective columns `date`, `amount_minor`, `type`, `merchant`, `category_id` and `original_description`.

### CLI

None.

## Approach

Extend T020's structure layer by layer. The pure rules live in `domain/insights.py`, the SQL aggregates in `db/repositories/insights.py`, and the wiring in `services/insights.py`, inside the `if ready:` branch that T020 left for this task.

**`domain/insights.py`** (pure, no I/O):
- `_literal(text: str) -> str` doubles `{` and `}`. Category and merchant names are put into title templates literally, so a brace in a name can't break `insight_text`. Counts and percentages are also put in literally, because `insight_text` formats every integer placeholder as money.
- `monthly_average(history: Sequence[int]) -> int` returns `divide_rounded(sum(max(v, 0) for v in history), len(history))`, or 0 when `history` is empty. It reuses `domain.reports.divide_rounded`.
- `@dataclass(frozen=True, slots=True) class MonthSeries: key: str; name: str; month_minor: int; history_minor: tuple[int, ...]`. This is the selected month plus one value per window month, oldest first. `key` is the category id as a string, or the merchant name.
- `@dataclass(frozen=True, slots=True) class AboveAverage: key: str; name: str; month_minor: int; average_minor: int; excess_minor: int; percent: int`.
- `category_creep(series: Sequence[MonthSeries]) -> list[AboveAverage]` applies the creep conditions and returns results biggest excess first.
- `creep_recommendation(found: AboveAverage, transaction_ids: Sequence[int]) -> Recommendation` builds a `kind=CREEP`, `key=found.key` recommendation with `amounts=(("excess", …), ("month_total", …), ("average", …), ("saving", …))`.
- `@dataclass(frozen=True, slots=True) class MonthPurchase: id: int; merchant: str; amount_minor: int` holds purchases only.
- `@dataclass(frozen=True, slots=True) class SmallPurchases: merchant: str; count: int; total_minor: int; transaction_ids: tuple[int, ...]`.
- `frequent_small_purchases(purchases: Sequence[MonthPurchase]) -> list[SmallPurchases]` and `small_purchases_recommendation(found: SmallPurchases) -> Recommendation`. The recommendation has `kind=SMALL_PURCHASES` and `key=merchant`.
- `biggest_risers(series: Sequence[MonthSeries], skip: Collection[str]) -> list[AboveAverage]`. It filters out merchants in `skip`, requires `any(v > 0 for v in history)` and `increase >= RISER_MIN_INCREASE_MINOR`, sorts by `(-increase, name)` and takes `RISER_COUNT`. `percent` is filled when the average is positive and is not shown.
- `riser_recommendation(found: AboveAverage, transaction_ids: Sequence[int]) -> Recommendation` has `kind=RISERS` and `key=merchant`.
- Update the `InsightKind` docstring to say that creep, small purchases and risers now exist.

**`db/repositories/insights.py`**:
- `merchant_spend_by_month(session, first, after) -> list[tuple[str, str, int]]` returns `(YYYY-MM, merchant, spend)` for purchases and refunds in `[first, after)`. It groups in SQL with `func.strftime` and `case` for the sign, the same way as `reports.spend_by_month_and_category`.
- `month_spending(session, first, after) -> list[SpendRow]` returns the selected month's purchases and refunds, oldest first. `SpendRow` is a frozen dataclass of `id, date, description (original_description), amount_minor, type, category_id, merchant`.
- Category monthly totals reuse `db.repositories.reports.spend_by_month_and_category` as they are.

**`services/insights.py`**:
- In `insights_for_month`, keep `first_month`. When `ready`, call a new `_history_items(session, selected, first_month) -> tuple[list[InsightItem], list[AboveUsual]]`, which:
  1. builds `window = average_window(selected, first_month)` and the range `[month_bounds(window[0] or selected).first, after)`;
  2. runs the three queries (category totals, merchant totals, month rows) and a `select(Category.id, Category.name, Category.colour_index)`;
  3. builds `MonthSeries` per category that has a positive selected-month total and per merchant;
  4. runs creep, then small purchases, then risers with `skip = {row.merchant for row in month_rows if row.category_id in creep_ids} | {s.merchant for s in small}`;
  5. turns each result into an `InsightItem` with `LinkedTransaction` rows built from `SpendRow`s. A refund's linked amount is negative, so it shows with a minus sign.
- Add `AboveUsual` (frozen dataclass: `category_id, name, colour_index, title, detail, amounts`, the latter three copied from the creep recommendation) and `InsightsReport.above_usual: list[AboveUsual]`. Its value is `[]` in `_empty_report` and when there is not enough history.
- Logs record counts only.

**`domain/thresholds.py`**: correct the comments on `RISER_COUNT` and `RISER_MIN_INCREASE_MINOR`, which wrongly say "categories" and "on the previous month". They should say "merchants" and "above their 12-month monthly average". Drop "not wired yet" for the creep, small-purchase and riser constants. Values do not change.

**Templates**: add `insights/_above_usual.html` and include it in `insights/index.html` as described in Design.

This is the simplest fit: the work goes in the slot T020 left, through the existing `Recommendation` and ranking types, with the SQL aggregates the task requires, no new dependency and no schema change.

## Slices

1. **Domain rules and thresholds comments.** Add `_literal`, `monthly_average`, `MonthSeries`, `AboveAverage`, `MonthPurchase`, `SmallPurchases` and the six rule and recommendation functions to `domain/insights.py`, and fix the comments in `thresholds.py`. Add the unit tests to `tests/unit/test_insights_domain.py`.
2. **Repository queries.** Add `merchant_spend_by_month`, `SpendRow` and `month_spending` to `db/repositories/insights.py`. Add a service-level unit test that the merchant totals net refunds and exclude repayments and rows outside the range.
3. **Service wiring.** Add `_history_items`, `AboveUsual` and `InsightsReport.above_usual` in `services/insights.py`. Add unit tests in `tests/unit/test_insights_service.py` using `db_session` and the builders: rules run only with 3 or more months; the creep-category merchant is skipped as a riser; linked transaction ids are right; the report is ranked with the total including the new items.
4. **Template.** Add `insights/_above_usual.html` and change `insights/index.html`. Add integration tests in `tests/integration/test_insights_routes.py`.
5. **Acceptance.** Delete the two skip decorators (AT-061, AT-065). Run `factory/validate all`, including `screens`, and check that `factory/screens/insights.png` still renders, now with the card.

## Test Plan

| Criterion | Test |
|---|---|
| AT-061, AT-065 enabled and passing | `tests/acceptance/test_f07_insights.py::test_f07_category_creep`, `::test_f07_frequent_small_purchases` (decorators deleted only) |
| Creep boundaries | `tests/unit/test_insights_domain.py`, parametrized `category_creep`. Average $200.00: month $240.00 (exactly 20%, not flagged), $238.00 (19%, not flagged), $240.01 (flagged). Average $50.00: month $69.99 ($19.99 excess, not flagged), $70.00 ($20.00, 40%, flagged). PRD example 150/250 alternating → 290: excess 9000, percent 45, saving 108000, title text. |
| Fewer than 12 months of history | `category_creep` with a 3-month history (average over 3 months); `monthly_average([])` returns 0 and nothing is flagged |
| Refund-heavy, negative totals | selected month negative → not flagged; a history month of −$50.00 counts as 0 in the average (average of [−5000, 20000, 20000] = 13333) |
| Average must be positive | history all 0 with month $300 → not flagged |
| Small purchases 7, 8, 9 | parametrized `frequent_small_purchases` with 7 / 8 / 9 purchases of $5.50 → none / one (count 8) / one (count 9) |
| Exactly $25.00 not small | 8 purchases at $25.00 → none; 7 at $24.99 plus 1 at $25.00 → none |
| Halving arithmetic | 20 × 550 → total 11000, saving 66000; an odd total such as 8 × 333 = 2664 → saving 15984; title and detail through `insight_text` give `20 purchases at EXAMPLE CAFE this month ($110)` and `Halving that would save about $660/year` |
| Risers top 3 only | 5 qualifying merchants → the 3 largest increases in order; a tie is ordered by name |
| Risers $29.99 vs $30.00 | increase 2999 → excluded; 3000 → included, saving 36000 |
| Risers skip | a merchant in `skip` is excluded and the next one moves up; a merchant with no positive history month is excluded |
| Braces in names | `_literal` makes a category named `A {b}` come out unchanged through `insight_text` |
| Service: history gate, skip, linking, ranking | `tests/unit/test_insights_service.py`: 2 months of data → no creep, small or riser items and `above_usual == []`. The AT-061 data: DINER is not a riser. The cafe data: linked ids are the 20 small purchases. The total equals the sum of savings and the order is biggest first. |
| Integration (PRD figures, page text and links) | `tests/integration/test_insights_routes.py`: seed the 12 diner months plus November $290, 20 × $5.50 EXAMPLE CAFE, and a riser whose category does not creep: EXAMPLE BOOKSHOP and EXAMPLE STATIONERS, both taught to Shopping. Each costs $100.00 in every history month. In November BOOKSHOP is $160.00 and STATIONERS is $40.00, so Shopping stays at $200.00 and does not creep, while BOOKSHOP rises $60. Then GET `/insights?month=2026-11`. (EXAMPLE CAFE matches no starter rule, so it lands in Other, which has no history and so no creep.) Check that the creep title, `$1,080/year`, the small-purchase texts, the riser title `You spent $60 more at EXAMPLE BOOKSHOP than your 12-month average` with `$720/year` (and no riser for STATIONERS), the `Above your usual` card row `$290.00 this month · average $200.00`, and the transaction links (`/transactions?month=2026-11&q=EXAMPLE+CAFE`) are present, and that DINER is not listed as a riser. With 2 months only: no `Above your usual` heading. |
| Unauthenticated / CSRF | Existing T020 tests for `GET /insights` cover the unchanged route |
| Screens | `factory/validate screens` renders `insights` and `insights-phone` without errors |
| `factory/validate all` | run at the end of slice 5 |

## Risks

- **Double counting in the total.** Creep and risers, or small purchases and risers, can describe the same money. The skips handle both. Small purchases inside a creep category are not skipped, because the task scopes the skip to risers. This is noted for T022/AT-070, whose test only checks order and sum consistency.
- **Rounding at the 20% boundary.** The checks use the rounded average, so an average that is not a whole number of hundredths could move a boundary by half a cent. The unit tests use exact averages, and the PRD gives no finer rule.
- **One-off big purchases look like risers.** The rule that a riser needs earlier spend removes brand-new merchants. A rarely used merchant can still appear, which is acceptable under the PRD's wording.
- **`insight_text` treats every integer as money.** Counts and percentages must be put in literally, not passed as amounts. Names must be brace-escaped, or the text falls back to the raw template. Unit tests cover both.
- **Screens.** The design dataset may or may not produce creep rows. Either state (rows or the muted empty line) is valid, and the screen test is unchanged.
- **Performance.** There are three grouped queries over 13 months, plus one month of rows. This is in line with the dashboard, which already passes its performance test.

## Decisions

1. **Creep average window.** The creep and riser average uses `average_window` (up to 12 calendar months before the selected month, none before the first month with data). Months with no spend count as 0. This reuses the dashboard's existing "12-month average" definition, so both pages agree.
2. **Negative months.** A negative monthly total (refunds beating purchases) counts as 0 in the average. A category whose selected-month total is 0 or negative never creeps. This applies the task's "negative category totals are ignored" in the same way as the charts' `clamp_positive`.
3. **Positive average required.** Creep needs a positive average. Otherwise "N% above" is undefined, and a category with no history is not creep.
4. **Exact comparisons and whole percent.** The 20% test is the exact integer comparison `excess*100 > average*20` on the rounded average. The shown percent is a whole number, rounded half away from zero. This follows the PRD ("more than 20%") and the design standard's whole percentages in insights.
5. **Small-purchase total.** The amount, the count and the saving all use only the purchases under $25.00 at that merchant, and refunds are ignored. In the PRD example these equal the merchant's month total, and the title pairs the count with that amount.
6. **Riser history required.** A riser must have positive spend in at least one month of its window. Otherwise a one-off purchase at a new merchant would claim a saving of its whole amount × 12.
7. **Riser skips.** Riser skips are applied before picking the top 3. They cover merchants with any selected-month transaction in a creep category (the task's assumption) and merchants that already have a small-purchases recommendation. This keeps the same money from being counted twice in the total, and the page still shows up to 3 risers.
8. **Riser saving and wording.** The riser saving is increase × 12. The wording is `You spent $X more at MERCHANT than your 12-month average`, with `$month this month · average $avg`. The PRD gives neither, and this matches the creep wording and the mockup's detail line.
9. **Page layout.** Creep results show twice: in the ranked list (with a saving and linked transactions) and in the mockup's "Above your usual" card below it. The card shows only with enough history, sits in a two-column grid whose second slot is left for T023's Budgets, and uses `data-testid="above-usual"`, not `recommendation`. The design standard puts the ranked list above the mockup's sections, and the test driver must not count creep twice.
10. **No sections for small purchases and risers.** These appear only in the ranked list, because the mockup has no section for them.
11. **Recommendation keys.** Creep uses the category id; small purchases and risers use the effective merchant name. These are stable keys for T024's dismissing.
12. **Literal text in templates.** Names, counts and percentages go into the title templates literally, with braces escaped. `insight_text` formats every integer placeholder as money, and a brace in a name would otherwise break the text.
13. **Thresholds comments.** The comments on `RISER_COUNT` and `RISER_MIN_INCREASE_MINOR` are corrected to "merchants" and "12-month monthly average", as the PRD says; values are unchanged.
