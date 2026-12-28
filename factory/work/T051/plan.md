# Task Plan — T051: Move Spend over time to Reporting

Task: T051
Run: RUN-2026-12-28-T051-PLAN
Date: 2026-12-28

## Goal

"Spend over time" is a panel on the Reporting page that follows the chosen timeframe and category, with month and year bars that open that month or year. The Dashboard no longer has the panel and links to Reporting with `See more in Reporting`.

## Acceptance Criteria

Bars (ADR-014):

1. Unit: Week and Month have one bar per day; Year one per month; All time one per month, or one per year when `first`..`last` touches more than 24 calendar months; Custom range one per day up to 31 days, one per month up to 24 calendar months touched, else one per year.
2. Each bar is cut to the timeframe (All time: first to last visible transaction). Yearly bars of a custom range that lie wholly outside the data are dropped from both ends.
3. Labels (design standard section 8): month view `5`; week view `Mon 9`; custom days `1 Nov`; months `Nov`, or `Nov 2026` when the bars span more than one year; years `2026`.
4. A month or year bar that overlaps the data links to `/reporting?month=YYYY-MM` or `?year=YYYY`, keeping `category`. Day bars and bars outside the data have no link.

Series:

5. Keys are categories, or merchants when a category is chosen. They are ranked once by net spend over the timeframe (positive only); the top five are named, in rank order. The rest are `All other categories` or `All other merchants`, present only when it has a non-zero value in some bar.
6. In each bar a key's negative spend counts as 0, before the "other" keys are summed. Purchases minus refunds only; repayments and hidden rows never count.
7. Categories keep their own colour; named merchants take `--chart-1` to `--chart-5` by rank; "other" is `--chart-13`.

Page:

8. The panel is `<section aria-labelledby="over-time-heading">` with the heading `Spend over time`, a legend, a `[data-chart]` element holding a `canvas`, and `<table data-testid="over-time-table" aria-labelledby="over-time-heading">`. The table has a header row (first cell, then one per series in legend order) and one row per bar: first cell the label, linked when the bar has a link; then every series' amount, zeros included. No `Spend by month and category` caption.
9. The panel shows whenever there are transactions and at least one bar, including a timeframe with no spending (empty bars, below the existing `No spending in this timeframe`).
10. Pressing anywhere in the column of a linked bar opens it; other columns do nothing. No selected-bar outline. No CSP or console errors.
11. The Dashboard has no "Spend over time" heading, chart or `over-time-heading`. Its totals, averages, doughnut and Top merchants are unchanged. `See more in Reporting` beside the "Spend by category" heading links to `/reporting?month=<shown month>`.
12. The Dashboard matches `dashboard.png` and `dashboard-phone.png`, apart from the removed panel and the added link.

PRD acceptance tests turned on: AT-166 to AT-171 (`tests/acceptance/test_f12_reporting_chart.py`, six tests) and AT-172, AT-173 (`tests/acceptance/test_f06_dashboard_reporting.py`, two tests). AT-157 is superseded by AT-173: delete `tests/acceptance/test_f06_dashboard_caption.py`.

## Design

### Domain: `domain/report_buckets.py` (new, pure)

- `BarUnit(StrEnum)`: `DAY`, `MONTH`, `YEAR`.
- `Bucket(start: date, end: date)`, frozen; `end` is the day after the last.
- `bar_unit(kind: PeriodKind, start: date, end: date) -> BarUnit`, where `start`/`end` are the listed days.
- `buckets(kind, start, end, first, last) -> tuple[BarUnit, list[Bucket]]`: calendar steps cut to `[start, end)`; applies the custom-year trim of criterion 2. Use date arithmetic, not `YYYY-MM` strings. Count calendar months as `(year * 12 + month)` differences, inclusive.
- `bar_labels(kind, unit, buckets) -> list[str]` (criterion 3) and `short_bar_labels(kind, unit, buckets) -> list[str]` for narrow screens: week `M 9`; other day bars `9`; months the initial (`N`); years `'26`. English names from constants (reuse `short_month_name`; add the weekday names here); never `%a`.
- `thresholds.py`: add `REPORT_DAY_BARS_MAX_DAYS = 31` and `REPORT_MONTH_BARS_MAX_MONTHS = 24` (used by both All time and custom); delete `SPEND_OVER_TIME_MONTHS`; reword the `CHART_TOP_CATEGORIES` comment to cover merchants.
- `domain/reports.py`: make `top_series` generic over the key (`def top_series[K: (int, str)](totals: dict[K, int], limit=...) -> list[K]`). Ties still break by key.

### Query: `db/repositories/reports.py`

`spend_by_bucket_and_key(session, first, after, unit: BarUnit, category_id: int | None) -> list[tuple[str, int | str, int]]`

- Bucket text is `strftime` of `%Y-%m-%d`, `%Y-%m` or `%Y` (SELECT and GROUP BY only).
- Key is `Transaction.category_id` when `category_id` is None; otherwise filter by the category and use `Transaction.merchant`.
- Conditions: `_in_range`, `type.in_(_SPENDING)`, `VISIBLE`.
- Match a row to a bucket with `bucket.start.isoformat()[:10 | 7 | 4]`.

### Service: `services/reporting.py`

```python
@dataclass(frozen=True, slots=True)
class ReportBar:
    label: str
    short_label: str
    link: PeriodParams | None


@dataclass(frozen=True, slots=True)
class ReportSeries:
    label: str
    colour_index: int
    values_minor: list[int]  # one per bar, never negative


@dataclass(frozen=True, slots=True)
class OverTime:
    unit: BarUnit
    bars: list[ReportBar]
    series: list[ReportSeries]
```

- `SpendReport` gains `over_time: OverTime | None` (None only with no transactions; update the positional constructor in the empty case).
- Build it from the `start`/`after` already computed in `spending_report`, and the chosen category.
- Ranking totals are each key's net sum of the query rows; ranking uses `top_series`. Keep the ranking step in its own function so T052 can reuse it for the breakdown.
- Constants: `OTHER_CATEGORIES_LABEL`, `OTHER_MERCHANTS_LABEL`, `OTHER_SERIES_COLOUR = 13`.
- Link: only for MONTH/YEAR units when `bucket.start <= last and bucket.end > first`; `(("month", "YYYY-MM"),)` or `(("year", "YYYY"),)`.

### Web

- `web/charts.py`: `bars_data(over_time: OverTime, currency: str, links: list[str | None])` returns `{"kind": "bar", "labels", "short_labels", "links", "selected": -1, "symbol", "series": [{"label", "colour", "values", "formatted"}]}`. `doughnut_data` is unchanged.
- `web/routes/reporting.py`: build `bar_urls = [links.to(b.link) if b.link else None]`; pass `bars` (the JSON) and `bar_urls` to the template.
- `reporting/index.html`:
  - Add `{% block scripts %}` with `/static/vendor/chart.umd.min.js` and `/static/js/charts.js`, as the Dashboard does.
  - Put the panel after the total card and after the `report.count == 0` block, outside that `if/else`, when `report.over_time and report.over_time.bars`. Keep the comment marking where T052 and T053 add reports (inside the `else`; move the panel above them so the order stays total, chart, reports).
  - Panel markup and classes: copy the Dashboard panel being removed (card, heading, legend `ul aria-label="Legend"` with `cat-dot cat-N`, chart box `h-60 max-md:h-44` with skeleton classes, canvas `aria-hidden="true"`), stacked full width: heading and legend on top, chart below, legend below the chart on phones. Legend items `min-w-0 break-all` so long merchant names wrap. Omit the legend `ul` when there are no series.
  - Table wrapper: `sr-only focus-within:not-sr-only focus-within:overflow-x-auto`, so a keyboard user sees the link they focus. First header cell `Day`, `Month` or `Year` by unit. Row headers are `<th scope="row">`, holding `<a href>` when linked. Amounts through `money`.
- `static/js/charts.js`:
  - `labels: data.labels`; x ticks callback returns `data.short_labels[value]` when `container.clientWidth < PHONE_CHART_WIDTH`, else the full label; `autoSkip: true`.
  - `onClick(event, _elements, chart)`: `chart.getElementsAtEventForMode(event, "index", {intersect: false, axis: "x"}, true)`, then `window.location.assign(data.links[index])` if not null.
  - `onHover`: same lookup; toggle the `cursor-pointer` class on the canvas (no inline style).
  - Tooltip: add `axis: "x"` to the existing index mode.
  - y scale: `suggestedMax: 10000` only when every value is 0, so an empty chart has sensible ticks.
  - Delete `selectedOutline`; update the header comment ("Dashboard" and "Reporting").
  - Merchant series need no special code: they carry their colour index.

### Dashboard

- `services/reports.py`: delete `SpendSeries`, `SpendOverTime`, `_over_time`, `over_time`, `OTHER_SERIES_*` and the unused imports. `window_first` uses `shift_month(selected, -AVERAGE_MONTHS)`.
- `routes/dashboard.py`: drop `bars_data` and `context["bars"]`.
- `dashboard/index.html`: delete the panel; drop `max-md:order-3` from Top merchants; update the header comment. In the category card's head, wrap the `h2` with a ghost link reading exactly `See more in Reporting` (no arrow), `href="/reporting?month={{ report.month }}"`, `text-sm font-semibold text-ui-accent-text`, at least 44 px high on phones (`max-md:inline-flex max-md:min-h-11 max-md:items-center`), wrapping allowed. It shows even when the month has no spending.

## Approach

Follow ADR-014 as written: a pure bucket module, one aggregate query, series assembly in `services/reporting.py`, and the existing `data-chart` pattern. Build the new chart on Reporting first, then remove the Dashboard's, so the chart code has a user at every step. No migration and no new dependency.

## Slices

1. `domain/report_buckets.py`, the thresholds and the generic `top_series`, with unit tests.
2. The bucket query, `OverTime` in `services/reporting.py`, with service tests; add the hidden equivalence entry.
3. `web/charts.py`, the route and the Reporting panel; route tests; enable AT-166 to AT-168, AT-170, AT-171 and AT-173's test.
4. `charts.js` presses, labels and empty axis; browser tests; enable AT-169.
5. Remove the Dashboard chart, add the link; move and update the old tests; delete the caption test file; enable AT-172; screens; `CHANGELOG.md` (under Unreleased, Changed: Spend over time is now on Reporting, follows its timeframe and category, and the Dashboard links there).

AT-173's test (`test_f06_the_reporting_chart_has_no_caption_text`) passes from slice 3; AT-172's from slice 5.

## Test Plan

| Criteria | Tests |
|---|---|
| 1-3 | New `tests/unit/test_report_buckets.py`, parametrised: week across a year end; February in a leap year; year view; All time at 24 and 25 months touched; custom at 31 and 32 days and at 24 and 25 months; cut first and last buckets; yearly trim both ends and range wholly outside the data; `0001`-to-`9998` range; every label and short-label form, including months spanning two years. |
| 4-7 | `tests/unit/test_reporting_service.py`: month and year links, none for days or outside the data; top five and "other" (categories and merchants); no "other" series with five or fewer; a refund-heavy key clamped per bar and ranked by net; repayments excluded; colours; only-refunds timeframe gives no series but all bars; `top_series` with string keys in `test_reports_domain.py`. AT-166, AT-167, AT-170, AT-171. |
| 8, 9 | AT-168, AT-171, AT-173. `tests/unit/test_charts_data.py`: replace the month bars test with one on an `OverTime` (labels, short labels, links, `selected` -1, formatted values) and remove `over_time` from `_report()`. `tests/integration/test_reporting_routes.py`: table header order equals the legend; links keep `category`; an empty timeframe still has the panel; no `style=` or inline script; no panel on a fresh account. |
| 10 | AT-169. New `tests/integration/test_reporting_browser.py` (`browser`): chart ready with no console errors; table named `Spend over time` takes no room (moved from the Dashboard test) and appears when a link in it is focused; pressing a day column leaves the URL unchanged; with a category, pressing a month column keeps `category=`; phone width draws without errors. |
| 11 | AT-172, AT-044 unedited. `test_dashboard_browser.py`: one chart, not two (rename the test) and remove the table test. `test_dashboard_routes.py`: update the "bars still show September" comment; assert the link's href. `test_reports_service.py`: delete the three `test_spend_over_time_*` tests and the `over_time` assertion (their cases move to `test_reporting_service.py`); keep a check that the 12-month average still reads 12 months back (existing test). |
| 12 | `factory/validate screens`. In `test_screens.py`, wait for drawn charts for `reporting*` as well as `dashboard*`. Compare `dashboard`, `dashboard-phone`, `reporting`, `reporting-phone`. |
| Hidden rows | `test_hidden_equivalence.py`: the report snapshots now carry `over_time`; add an All time entry with the Groceries category so the merchant grouping is compared. |

Enabling acceptance tests means deleting the `skip` decorator only (and leaving `@pytest.mark.browser`). Finish with `factory/validate all`.

## Risks

- AT-169 clicks at 10.5/12 of the canvas width, which includes the y axis. The index-mode lookup on x tolerates this; do not add a left legend or extra x padding.
- AT-171 reads 10 bars from a range with no spending, so the panel must not sit inside the `report.count != 0` branch.
- Thirty-one day labels on a narrow screen rely on `autoSkip`; check `reporting-phone`.
- Existing T050 tests of the empty timeframe must still pass with the panel present; if one assumes no chart, check it against criterion 9 before touching it.

## Decisions

- The panel shows in a timeframe with no spending (empty bars under the existing message): AT-171 reads the bars of such a range.
- The "other" series appears only when it has a value: AT-166 expects just the two categories, and an all-zero legend entry says nothing.
- Narrow-screen labels are `M 9`, day number, month initial and `'26`; the table's first column is headed Day, Month or Year: ADR-014 asks for short labels without naming them.
- The hidden table becomes visible while a link in it has keyboard focus: the design standard requires visible focus.
- The selected-bar outline code is deleted, while the data still carries `selected: -1` as ADR-014 lists: no page draws an outline any more.
- An all-zero chart gets a y-axis maximum of 100 units: otherwise the ticks repeat zero.
