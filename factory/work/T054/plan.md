# Task Plan — T054: Show the merchants behind a category increase

Task: T054
Run: RUN-2026-12-28-T054-PLAN
Date: 2026-12-28

## Goal

A category increase on Insights shows the category's spend in the selected month beside up to three previous months, lists the merchants behind the increase, and links to Reporting for that month and category. The recommendation itself (rule, title, detail, saving, ranking, "Not relevant", transaction list) does not change.

## Acceptance Criteria

1. Every category increase recommendation (`data-kind="creep"`) shows up to three months before the selected one, oldest first, then the selected month. Only months at or after the first month with data are shown. A month with no spend in the category shows zero.
2. It lists up to five merchants whose spend in that category in the selected month is above their own monthly average over the category's average window (`average_window`, up to 12 months; a negative month counts as 0). Largest increase first, ties by name. Each shows this month's spend and the increase (spend minus average), and `New` when it had no positive spend in that category in the window.
3. Page contract, all inside the `recommendation` element, after its detail:
   - `insight-month`, one per month, holding the month name and amount.
   - `insight-merchant-row`, holding `insight-merchant-name` (the name only), `insight-merchant-spend` (the amount only), `insight-merchant-increase` (`up <amount>`) and, only when new, `insight-merchant-new` (`New`).
   - `see-in-reporting`, an `<a>` to `/reporting?month=<selected month>&category=<category id>`.
4. No other recommendation kind has any of these elements. The Dashboard cards and "Above your usual" are unchanged.
5. The added wording contains neither "recurring", "went up" nor another rule's title text.
6. Hidden transactions do not count in the months or the merchants.
7. The block follows design standard section 8, fits 390 px and 1440 px without horizontal scrolling, and works in light and dark mode. The rest of the screen still matches `insights.png` and `insights-phone.png`.

Acceptance tests turned on (in `tests/acceptance/test_f07_insights_increase.py`; delete the four `skip` decorators only):

- AT-183 `test_f07_a_category_increase_shows_the_previous_months`
- AT-184 `test_f07_a_category_increase_lists_the_merchants_behind_it`
- AT-185 `test_f07_see_in_reporting_opens_the_month_and_category`
- AT-186 `test_f07_a_category_increase_shows_fewer_months_with_less_data`

`tests/acceptance/test_f07_insights.py` passes unedited.

## Design

### Data

No schema change, migration or new dependency.

`domain/thresholds.py`: `CREEP_PREVIOUS_MONTHS = 3` and `CREEP_MERCHANTS_SHOWN = 5`, each with a PRD 006 comment.

`domain/insights.py`:

```python
@dataclass(frozen=True, slots=True)
class MerchantIncrease:
    merchant: str
    month_minor: int
    increase_minor: int
    is_new: bool

def merchant_increases(series: Sequence[MonthSeries]) -> list[MerchantIncrease]
```

`MonthSeries.key` and `name` are the merchant; `history_minor` is its spend in the category for each window month, zeros included. Keep a merchant when `month_minor > monthly_average(history_minor)`. `is_new` is `not any(v > 0 for v in history_minor)`. Sort by `(-increase_minor, merchant)` and cut to `CREEP_MERCHANTS_SHOWN`.

`db/repositories/insights.py`, the one new query:

```python
def category_merchant_spend_by_month(
    session: Session, first: dt.date, after: dt.date, category_ids: Collection[int]
) -> list[tuple[str, int, str, int]]:  # (YYYY-MM, category_id, merchant, spend)
```

Same shape as `merchant_spend_by_month` (purchases minus refunds, repayments excluded, `VISIBLE`, `[first, after)`), also filtered to `category_ids` and grouped by month, category and merchant.

`services/insights.py`:

```python
@dataclass(frozen=True, slots=True)
class MonthSpend:
    month: str  # YYYY-MM
    spend_minor: int


@dataclass(frozen=True, slots=True)
class CategoryIncrease:
    category_id: int
    months: tuple[MonthSpend, ...]  # previous months oldest first, then the selected one
    merchants: tuple[MerchantIncrease, ...]
```

`InsightItem` gains `increase: CategoryIncrease | None = None`.

In `_history_items`, for the creeping categories only:

- Run the new query once with the `first` and `after` already computed there (skip it when nothing creeps).
- Months are `[*window[-CREEP_PREVIOUS_MONTHS:], selected]`. Amounts come from the existing `category_totals.get((month, category_id), 0)`. `window` already starts no earlier than the data.
- Merchant series cover the merchants that have a selected-month row in that category (from `month_rows`); spend comes from the new query's result, 0 when absent.

### UI

`web/routes/insights.py`: add `Links.reporting(month: str, category_id: int) -> str`, returning `/reporting?{urlencode({'month': month, 'category': category_id})}`. No route or context change otherwise; the HTMX dismiss and undo fragments already render `_recommendation.html` with `links`.

`insights/_recommendation.html`: inside `{% if item.increase %}`, a full-width block after the header flex row (icon, title and detail, saving) and before the dismiss form and the `<details>`, separated by `mt-3 border-t border-ui-warning/30 pt-3`:

1. Small muted heading `Month by month`, then a wrapping flex list of tiles (`flex-1 basis-28`, `rounded-md bg-ui-surface px-3 py-2`), each an `insight-month` with the month (`month_label`, muted) over the amount (`money`, `tabular-nums`). The selected month, last, has its amount in bold. Four fit in one row on desktop; they wrap two to a row on a phone.
2. Only when `merchants` is non-empty: small muted heading `Behind the increase` and a `<ul>` styled like the transaction list (rows with `border-b border-ui-border`, `flex flex-wrap justify-between`). Left: name in `font-mono text-sm break-words`, then the `New` tag (small square tag, `rounded-sm bg-ui-surface px-1.5 text-xs font-semibold`). Right: this month's spend (`font-semibold`), then `up <amount>` (muted), both `money` and `tabular-nums`.
3. Link `See in Reporting` (`data-testid="see-in-reporting"`, `inline-flex min-h-11 items-center font-semibold text-ui-accent-text md:min-h-9`).

No icons, charts, `style=` attributes or script.

`CHANGELOG.md`, under Unreleased / Added: a category that is well above its usual level on Insights now shows the previous months, the merchants behind the increase and a link to Reporting.

## Approach

Follow ADR-014 "Category increases". The category totals and window already exist in `_history_items`, so only the merchant breakdown needs a query. The selection rule is a pure domain function that reuses `monthly_average`, so merchants are averaged the same way as categories. `top_recommendations` (Dashboard) and `dismiss` share `_ranked_items` and will carry the view unused; that costs one bounded query and keeps one code path.

Files affected:

- `src/spend_tracker/domain/thresholds.py`, `domain/insights.py`
- `src/spend_tracker/db/repositories/insights.py`
- `src/spend_tracker/services/insights.py`
- `src/spend_tracker/web/routes/insights.py`
- `src/spend_tracker/web/templates/insights/_recommendation.html`
- `CHANGELOG.md`
- tests listed below

Not touched: `_above_usual.html`, `_content.html`, `dashboard/`, the creep rule and `Recommendation`.

## Slices

1. Constants and `merchant_increases`, with unit tests.
2. The repository query, `CategoryIncrease` on `InsightItem` in the service, service unit tests and the hidden equivalence line.
3. `Links.reporting`, the template block and the route integration tests; run `factory/validate build` so new utility classes are compiled.
4. Delete the four `skip` decorators, add the changelog line, run `factory/validate all` and check `factory/screens/insights.png` and `insights-phone.png`.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | AT-183, AT-186. `tests/unit/test_insights_service.py`: a previous month with no spend in the category shows 0; only three previous months when more data exists; a refund-heavy month shows its net (negative) amount. |
| 2 | AT-184. `tests/unit/test_insights_domain.py`: order and name tie-break; cap of five; a merchant equal to or below its average is left out; average includes zero months and counts negative months as 0; `New` when the history is all zero or negative; empty input. Service test: a merchant's spend in another category does not count towards this one. |
| 3 | AT-184, AT-185. `tests/integration/test_insights_routes.py`: the elements sit inside the creep `recommendation` after its detail; the `see-in-reporting` href has the month and category id; no `insight-merchant-new` on a merchant that is not new; the dismiss HTMX fragment for another entry still contains the block. |
| 4 | Service test: `increase` is None for every other kind. Integration test: a non-creep recommendation has no `insight-*` or `see-in-reporting` element. Existing Dashboard tests pass unedited. |
| 5 | Integration test: the text of the added block, excluding merchant names, contains none of "recurring", "went up", "new this quarter", "in fees and interest", "purchases at", "more at". `test_f07_insights.py` passes unedited. |
| 6 | `tests/integration/test_hidden_equivalence.py`: add to `_snapshot` a direct call of `category_merchant_spend_by_month` over every category id and the whole seeded date range. `insights_for_month` there already covers the page result. |
| 7 | `factory/validate screens` (`insights`, `insights-phone`; no seed change expected), compared with the mockups and design standard section 8 by QA. |

Existing authentication and CSRF tests cover the route, which is unchanged. `test_insights_performance.py` passes unedited.

## Risks

- The added text is part of each recommendation's text, which the acceptance driver searches. Merchant names already appear there through the transaction list, so only month names and amounts are new matches.
- If the insights screen seed produces no category increase, the screenshots will not show the block. Build should check this and, if so, report it; the route tests still cover the markup.

## Decisions

- Month amounts are net spend, so a previous month where refunds beat purchases shows a negative amount with a minus sign. This matches how spend is counted elsewhere; only a month with no rows shows zero.
- With no merchant above its own average, the merchant heading and list are omitted; the months and link stay. An empty list would say nothing.
- Equal increases are ordered by merchant name; months are labelled in full and amounts keep their cents. This matches the other rules and the PRD examples.
- Wording is `Month by month`, `Behind the increase`, `up <amount>`, `New`, `See in Reporting`, full width under the header and above "Not relevant". It avoids other rules' title text and fits a phone.
- The hidden equivalence test calls the new query directly, because its seed data is not guaranteed to produce a category increase.
