# Task Plan — T052: Break the report down by category or merchant

Task: T052
Run: RUN-2026-12-28-T052-PLAN
Date: 2026-12-28

## Goal

The Reporting page shows where the money went in the chosen timeframe: a "Breakdown" card with a doughnut and a table, by category, or by merchant when a category is chosen. Each row has its spend, share and change from the previous timeframe, and pressing a category's name chooses that category.

## Acceptance Criteria

1. The "Breakdown" card sits below "Spend over time" and is shown only when `report.count` is above 0. With no spending, `report-empty` covers it and there is no card.
2. With All categories there is one row for every category that has a purchase or refund in the timeframe (net zero or negative included; repayments and hidden rows never count). Rows are ordered by spend, largest first, ties by category sort order then id.
3. With a category chosen there is one row for each of the top five merchants (positive net spend, ties by name), in the chart's ranking and colours (`cat-1` to `cat-5`), then one `All other merchants` row (`cat-13`) when any other merchant has a purchase or refund in the timeframe. The `All other merchants` row is always last, whatever its amount.
4. Share has one decimal (`64.3%`) and is of the sum of the rows with positive spend. A row with spend of 0 or less shows `—`.
5. With a comparison, each row's change reads `up $X`, `down $X` or `no change`, against the same key in the comparison period (a key with nothing there counts as 0). For `All other merchants`, previous = previous total of the category minus the previous spend of the named five.
6. With no comparison (All time, or no earlier data) there is no `breakdown-change` element and no "Change" header.
7. Page contract: each `breakdown-row` holds `breakdown-name`, `breakdown-spend`, `breakdown-share` and, per 5 and 6, `breakdown-change`.
8. With All categories, a category's name is a link whose text is exactly the name, to the same timeframe with `category=<id>`. Merchant names and `All other merchants` are not links.
9. The doughnut draws the positive rows in the rows' colours. Its centre shows the total (`report.total_minor`) and `N categories` / `N merchants` (singular for 1), where N counts the keys with positive spend. With no positive row there is no doughnut and the table remains.
10. The layout follows design standard section 8: doughnut beside the table on desktop, stacked with the table as a list on phones, no horizontal scroll at 390 px (long merchant names wrap), colours from tokens in light and dark, no `style=` and no inline script.
11. PRD acceptance tests turned on, by deleting only their `skip` decorators in `tests/acceptance/test_f12_reporting_reports.py`:
    - AT-174 `test_f12_the_breakdown_lists_categories_with_share_and_change`
    - AT-175 `test_f12_with_a_category_the_breakdown_lists_its_merchants`
    - AT-176 `test_f12_pressing_a_category_in_the_breakdown_chooses_it`

## Design

### UI

There is no mockup. Follow the "Spend by category" card in `factory/design/screens/dashboard.png` and its markup in `templates/dashboard/index.html`.

New partial `web/templates/reporting/_breakdown.html`, included from `reporting/index.html` inside the existing `{% if report.count != 0 %}` block (keep a comment there for T053). The included template has `report`, `links`, `doughnut`, `currency` and `timeframe` in context.

- `<section>` with the page's card classes and `aria-labelledby="breakdown-heading"`; `<h2 id="breakdown-heading" class="text-md font-bold">Breakdown</h2>`.
- Body: `flex items-start gap-6 max-md:flex-col max-md:items-stretch`.
- Doughnut (only when `doughnut` is not none): the Dashboard's container (`relative size-42 shrink-0 animate-pulse rounded-full bg-ui-surface-muted max-md:mx-auto max-md:size-40`, `data-chart='{{ doughnut | tojson }}'`, `<canvas aria-hidden="true">`, centred overlay with total and count label).
- Table: `w-full border-collapse tabular-nums`, `sr-only` caption `Spend by category` or `Spend by merchant`. Headers: `Category` or `Merchant`, `Spend`, `Share`, `Change` (the last only with a comparison), styled as on the Dashboard, `thead` `max-md:hidden`.
- Row `<tr data-testid="breakdown-row">`: first cell holds `<span class="cat-dot cat-N">` and a separate `<span data-testid="breakdown-name">` (a `<a class="text-ui-accent-text hover:underline">` inside it for categories); then spend, share, change cells carrying their test ids. Amounts through `money`, share through `percent`.
- Change text: `"no change"` when 0, else `("up " or "down ") ~ (change | abs | money(currency))`. Plain muted text, no chip.
- Phone: each row is `max-md:flex max-md:flex-wrap` (body `max-md:block`), name and spend on the first line, share and change on the second. Name cell `min-w-0 wrap-anywhere`; the category link gets `max-md:inline-flex max-md:min-h-11 max-md:items-center`. All rows are shown (no expand toggle).

### Data model and HTTP

No migration, no new route or query parameter. `GET /reporting` only gains content.

### Service contract (`services/reporting.py`)

```python
@dataclass(frozen=True, slots=True)
class BreakdownRow:
    name: str
    colour_index: int
    category_id: int | None   # set only for a category row (the link)
    spend_minor: int
    share_tenths: int | None  # None unless spend is positive
    change_minor: int | None  # None with no comparison

@dataclass(frozen=True, slots=True)
class Breakdown:
    rows: list[BreakdownRow]
    positive_count: int       # categories or merchants with positive spend

    @property
    def slices(self) -> list[BreakdownRow]:  # rows with spend above 0
```

`SpendReport` gains `breakdown: Breakdown | None` as its last field (None only with no transactions; update the positional early return).

## Approach

Extend the existing report; reuse `percent_tenths`, `top_series`, `CHART_TOP_CATEGORIES`, the `percent` filter and the `charts.js` doughnut (no JavaScript change).

- `db/repositories/reports.py`: add `spend_and_count_by_key(session, first, after, category_id) -> list[tuple[int | str, int, int]]`, grouped by category id (`category_id` None) or merchant (given), with the same conditions as `spend_by_bucket_and_key`: range on `date`, `_SPENDING`, `VISIBLE`. The count is in ADR-014's query list and T053 uses it.
- `services/reporting.py`:
  - In `spending_report`, call the query once for the timeframe and, only when there is a comparison, once for the comparison period.
  - Rank once, as ADR-014 requires: `ranked = top_series({key: spend})` from the timeframe's rows. Pass `ranked` into `_over_time` and `_series_values` and into the breakdown builder. Remove `rank_keys`, which nothing else uses (check with Grep).
  - `_breakdown(...)` builds the rows per criteria 2 to 5. Category rows take name and colour from `categories`; the list is already in sort order, so sort by `(-spend, position in that list)`. Merchant rows take colour = rank and, for the rest, `OTHER_SERIES_COLOUR` and `OTHER_MERCHANTS_LABEL`. The share denominator is the sum of the rows' positive spends.
- `web/charts.py`: add `breakdown_data(breakdown: Breakdown, currency: str) -> dict[str, object] | None`, returning the same shape as `doughnut_data` (`kind`, `values`, `colours`, `labels`, `formatted`) from `breakdown.slices`, or None when empty.
- `web/routes/reporting.py`: pass `doughnut` to the template; add `Links.choose(category_id: int, timeframe: PeriodParams) -> str` returning `Links(category_id).to(timeframe)`. The template calls `links.choose(row.category_id, timeframe.params)`.

`domain/` and `thresholds.py` are unchanged.

## Slices

1. Query and service: `spend_and_count_by_key`, the dataclasses, single ranking shared with the chart, `_breakdown`; unit tests.
2. Web: `breakdown_data`, `Links.choose`, the partial and the include; unit and route tests.
3. Scope the chart locator in `tests/integration/test_reporting_browser.py` to the "Spend over time" section and add the layout test; extend the hidden equivalence test.
4. Enable AT-174 to AT-176; add a line to `CHANGELOG.md` (with the other Reporting entries) and a sentence to the README's "Reporting" section (breakdown and pressing a category).

## Test Plan

| Criteria | Tests |
|---|---|
| 2, 4, 5, 11 | AT-174; unit tests in `tests/unit/test_reporting_service.py`: order with a tie, repayments left out, negative and zero-net categories listed with no share, a category only in the previous period not listed, change up, down and 0, a key new this period |
| 3, 4, 5 | AT-175; unit tests with seven or more merchants (extend `_seed` to take a merchant, or add a second seeding helper): five named with colours 1 to 5 in the same order as `over_time.series`, the other row's spend and previous amount (including a merchant only in the previous period), rows summing to `total_minor` and changes to `comparison.change_minor`, no other row with five or fewer, a refunds-only category giving only the other row |
| 6, 7 | route tests in `tests/integration/test_reporting_routes.py`: `month=all` and the earliest month have rows and no `breakdown-change`; `2026-11` words `down` for the refunded category |
| 1 | route test: a timeframe with no spending has no `breakdown-row` and no "Breakdown" heading |
| 8 | AT-176; route test: the link keeps a custom range's `from` and `to`; with a category chosen no breakdown name is a link |
| 9 | unit tests in `tests/unit/test_charts_data.py` for `breakdown_data` (positive rows only, None when none); route test for the centre label and for no doughnut with only refunds |
| 10 | browser test: at 390 px and 1440 px, light and `emulate_media(color_scheme="dark")`, both charts get `data-chart-ready`, no console errors, `scrollWidth` within the viewport, with a long one-word merchant name and a category chosen. The existing `test_the_chart_needs_no_inline_style_or_script` covers the CSP markup |
| hidden rows | `tests/integration/test_hidden_equivalence.py`: the new query is read through `spending_report`, already in `_snapshot` (all categories and Groceries). Add the new read to its comment and assert the `report november` and `report category` breakdowns have rows, so the comparison is not empty against empty |

Run `factory/validate all`.

## Risks

- A second chart on the page breaks the page-wide `[data-chart-ready] canvas` locator in `tests/integration/test_reporting_browser.py` (Playwright strict mode). Slice 3 scopes it. The acceptance chart test is already scoped to its panel and must not be edited.
- The chart clamps a merchant's negative spend to 0 per bar while the breakdown uses net spend, so the two "All other merchants" amounts can differ. This is as ADR-014 describes.
- Two doughnut layouts (Dashboard and Reporting) are similar markup. Leave the Dashboard unchanged; no shared macro in this task.
- There are no reporting screenshots until T053, so QA judges criterion 10 from the browser test.

## Decisions

Each is in the decision log.

1. `All other merchants` is the net spend of every merchant outside the named five, and its previous amount is the previous total less the named five's previous spend, so rows and changes add up to the total and its change. It appears only when another merchant has a purchase or refund in the timeframe.
2. Share is of the sum of the rows with positive spend, and a row of 0 or less shows `—`, matching the doughnut slices and the Dashboard.
3. The doughnut centre shows the total and the number of categories or merchants with positive spend; with no positive row the doughnut is left out. The `All other merchants` slice stands for several merchants, so counting slices would be wrong.
4. The `reporting` and `reporting-phone` screenshot tests stay with T053, whose task file lists them; T052 checks layout in the browser test.
