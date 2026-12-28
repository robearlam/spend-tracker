# Task Plan — T050: Reporting page with timeframe, comparison and category

Task: T050
Run: RUN-2026-12-28-T050-PLAN
Date: 2026-12-28

## Goal

A logged-in user opens Reporting from the menu and sees the total spend for a week, month, year, all time or a custom range, with its change from the previous timeframe. A category picker narrows both to one category. The timeframe and category are in the address.

## Acceptance Criteria

Acceptance tests turned on: AT-158, AT-159, AT-160, AT-161, AT-162, AT-163, AT-164, AT-165 (all of `tests/acceptance/test_f12_reporting.py`; delete the eight `skip` decorators only).

1. `GET /reporting` needs a login (303 to `/login` without one), reads only, and opens on the latest month with data.
2. `month`, `week`, `year`, `from`, `to`, `shown_from`, `shown_to` behave exactly as on Transactions (ADR-013: fallbacks, arrows stop at the data, refused range keeps the shown one and says `The end date must be on or after the start date`).
3. `category=<id>` is carried by every picker link, both arrows, the range form and the category form. An empty, unknown or non-numeric value means All categories.
4. `report-total` holds only the amount: purchases minus refunds for the timeframe and category, without repayments or hidden rows.
5. `report-change` compares with the previous week, month or year, or the same number of days before a custom range:
   - `up $210.00 (60%) from October 2026 ($350.00)`; `down` for a fall; `no change from October 2026 ($560.00)` when equal.
   - The previous timeframe is named as the picker names it (`2025`, `02/11/2026 – 08/11/2026`); a custom one is `22/10/2026 – 31/10/2026` in the account's date format.
   - The percentage is whole and appears only when the previous spend is above 0.
6. When the previous timeframe ends before the first visible transaction of any category, or would fall before year 1, `report-change` is absent and `report-no-comparison` reads `No earlier data to compare`. For All time both are absent.
7. With no purchase or refund in the timeframe for the category, `report-empty` reads `No spending in this timeframe`; the total card (`$0.00`) and its comparison stay.
8. With no transactions, only the header and an empty state show, with `Import statements` linking to `/import`. No picker, total or category select.
9. The menu has eight items with Reporting between Review and Insights, its own icon, and `aria-current` on `/reporting`. A chosen month is carried to Reporting and, in month view only, from it. Week, year, all time, custom and category are never carried.
10. The screen is usable at 1440 px and 390 px, light and dark, with no inline script or `style=`; the eight items fit the sidebar, icon sidebar and phone drawer.
11. `CHANGELOG.md` and README describe the page.

## Design

### Routes

`GET /reporting` in the new `web/routes/reporting.py`. Query parameters: the seven above (`from` and `to` as aliases) plus `category`. `open` and `page` are left to T053; no HTMX fragment in this task. No CLI or data model change, and no migration.

### Domain

- `domain/periods.py`: `comparison_period(period: Period) -> Period | None`.
  - WEEK, MONTH, YEAR: `previous_period(period)`; None if `period.start == date.min` (check before calling, or it overflows).
  - CUSTOM: the `end - start` days ending at `period.start`; None if `period.start - date.min` is less than that length.
  - ALL: None.
  - `previous_period` is unchanged.
- `domain/reports.py`: `whole_percent(part: int, whole: int) -> int | None`: None when `whole <= 0`, else `divide_rounded(part * 100, whole)`.

### Query

`db/repositories/reports.py`: `spend_and_count(session, first, after, category_id: int | None) -> tuple[int, int]`: `coalesce(sum(_SPEND), 0)` and `count(id)` with `_in_range`, `type.in_(_SPENDING)`, `VISIBLE` and the category when given.

### Service (`services/reporting.py`, never commits)

```python
@dataclass(frozen=True, slots=True)
class Comparison:
    period: Period
    previous_minor: int
    change_minor: int        # total - previous, signed
    percent: int | None      # signed whole percent; None unless previous > 0
    def label(self, date_format: str) -> str: ...

@dataclass(frozen=True, slots=True)
class SpendReport:
    has_any_transactions: bool
    timeframe: TimeframeView | None      # None only with no transactions
    categories: list[CategoryChoice]
    category_id: int | None              # resolved; None is All categories
    total_minor: int
    count: int                           # purchases plus refunds
    comparison: Comparison | None
    no_earlier_data: bool                # True only for a bounded timeframe with no comparison

def spending_report(session, *, category_id, month, week, year, date_from, date_to,
                    shown_from, shown_to) -> SpendReport
```

- Data span from `tx_queries.month_range`; timeframe from `resolve_timeframe`; categories from `services.categories.category_choices`.
- Bounds are `timeframe.period.start` and `.end`; for All time (period None) `first` and `last + 1 day`.
- No comparison if `comparison_period` is None or its `end <= first`.
- `Comparison.label`: `period_label` for week, month and year. For custom, join `format_date(start)` and `format_date(last)` with an en dash (`period_label` raises for custom; leave it so).

### Web

- The route has a small frozen `Links` class like the Transactions one: `to(params)` gives `/reporting?` + `urlencode(params + category)`.
- `selected_month` is `month_of(period.start)` when `timeframe.kind` is MONTH, else `""`. `active` is `"reporting"`.
- Context also has `currency` and `date_format` from `imports.display_settings`.
- `web/formatting.py`: filter `whole_percent(value: int) -> str` (`"60%"`), registered in `templating.py`.

### UI (`templates/reporting/index.html`, extends `frame.html`)

Block title `Reporting`. Use the design-token classes of the existing pages; content width is the default 1200 px.

1. **Header**, laid out like Transactions (`flex justify-between`, stacked on phones): `h1` "Reporting" on the left. On the right, stacked: `timeframe_picker(timeframe, date_format, links.to, "/reporting", [("category", report.category_id)])`, then the category form. Both only when there are transactions.
2. **Category form**: `<form method="get" action="/reporting" id="category-form">`.
   - A hidden input for each `(name, value)` of `timeframe.params`.
   - `<select name="category" data-testid="category-filter" data-autosubmit aria-label="Category">` with `control_class`, first option value `""` "All categories", then each category, the chosen one `selected`.
   - A colour dot (`cat-dot cat-N`) over the select's left edge when a category is chosen (server-rendered; no `data-category-select`, which belongs to the edit form script).
   - `<noscript>` holding an "Apply" submit button.
   - Width about `md:w-60`; full width on phones; controls at least 44 px high on phones.
3. **Total card** (same card classes as `total_stat`, but its own markup): "Total spend"; the amount at `text-3xl tabular-nums` in an element with `data-testid="report-total"`; "N purchases and refunds" (singular for 1); then
   - with a comparison: an `aria-hidden` ▲ (`text-ui-warning`) or ▼ (`text-ui-positive`), none when unchanged, and **beside it** a `<span data-testid="report-change">` holding the whole sentence as one text node, with no nested tags (the driver joins separate text nodes with spaces);
   - else if `no_earlier_data`: `<p data-testid="report-no-comparison">No earlier data to compare</p>`.
4. **No spending** (`count == 0`): a card with a centred muted `<p data-testid="report-empty">No spending in this timeframe</p>`. Leave an `else` branch for T051 to T053 to add their sections to (no placeholder text).
5. **No transactions**: the card and `empty_state("reporting", "No transactions yet", <one sentence>, "Import statements", "/import")`, as on Transactions.

### Navigation

- `macros/nav.html`: add `("reporting", "/reporting", "Reporting")` between review and insights, and `"reporting"` to `month_pages`.
- `macros/icons.html`: add `reporting`, a pie chart in the same stroke style (`<path d="M21.2 15.9A10 10 0 1 1 8 2.8M22 12A10 10 0 0 0 12 2v10z"/>`). Do not reuse the brand bars.

## Approach

Reuse T049's `resolve_timeframe` and `timeframe_picker` unchanged, so Reporting and Transactions cannot differ on what a timeframe means. Add one pure comparison function, one SQL aggregate, a thin read-only service, one route and one template. Totals are summed in SQL, so All time stays cheap. `services/reports.py` (the Dashboard) is not touched.

Files: `domain/periods.py`, `domain/reports.py`, `db/repositories/reports.py`, `services/reporting.py` (new), `web/routes/reporting.py` (new), `web/templates/reporting/index.html` (new), `web/templates/macros/nav.html`, `macros/icons.html`, `web/formatting.py`, `web/templating.py`, `app.py` (include the router), `README.md`, `CHANGELOG.md`, and the tests below. Run `factory/validate build` so new Tailwind classes are compiled.

## Slices

1. `comparison_period` and `whole_percent` with unit tests.
2. `spend_and_count`, `services/reporting.py` with unit tests, and the new calls in the hidden equivalence test.
3. Filter, route, template, router registration, navigation item and icon; integration tests; enable the eight acceptance tests.
4. Screen tests, README (a short "Reporting" section before "Run on Proxmox"), CHANGELOG line under Unreleased "Added"; `factory/validate all`; look at the two screenshots.

## Test Plan

| Criteria | Tests |
|---|---|
| 1, 4, 5, 8, 9 | AT-158, AT-162, AT-164, AT-165 |
| 2, 6 | AT-159, AT-160, AT-161 |
| 3 | AT-163 |

- **Unit, `tests/unit/test_periods.py`:** `comparison_period` table: week; month across a year end; March (previous February, leap year); year; custom of 1 and 10 days (01/11 to 10/11 gives 22/10 to 31/10); All; year 1 for month, year and custom (None).
- **Unit, `tests/unit/test_reports_domain.py`:** `whole_percent`: 60, 140, a half rounding away from zero, negative change, previous 0 and negative (None).
- **Unit, `tests/unit/test_reporting_service.py`** (new, `db_session`): no transactions; refunds subtract and repayments are ignored; category narrows total and comparison; previous timeframe empty but after the first data gives a comparison of 0; previous ending before the data sets `no_earlier_data`; data only in another category still counts as earlier data; All time has neither; unknown category id resolves to None.
- **Integration, `tests/integration/test_reporting_routes.py`** (new):
  - Category kept in every picker link, both arrows, the range form's hidden fields and the category form's hidden timeframe; `category=abc`, `999` and empty mean All.
  - `down` and `no change` wording; a negative previous amount has no percentage.
  - All time shows neither comparison element; an empty month or week shows `report-empty` and `$0.00`.
  - `month=all`, a week and a custom view carry no month in the nav links; month view does (Insights, Dashboard, Transactions); `aria-current` is on Reporting.
  - The nav order is checked by AT-162.
- **Existing tests to extend:** add `/reporting` to `PAGES` in `test_cache_headers.py` (and to the unauthenticated-redirect list in `test_auth_gate.py` if it lists pages).
- **Hidden equivalence (`test_hidden_equivalence.py`, `_snapshot`):** add `reporting.spending_report` for month `2026-12` and `2026-11`, a week, a year, All time, a custom range after the data, and one with the Groceries category.
- **Screens:** add `reporting` and `reporting-phone` (path `/reporting`) to `DELIVERED` and `NEEDS_HISTORY` in `tests/screens/test_screens.py`.
- A CSRF test is not needed: the route is GET only.

## Risks

- `link_href` in the driver takes the first link with a given text, so no other link on the page may be named Week, Month, Year, All time, Custom range or Import statements.
- The driver finds the range form as the only `/reporting` form containing `shown_from`; do not put `shown_from` in the category form.
- The picker macro's wrapper is right-aligned (`items-end`); check that it and the category select line up at tablet and phone widths.

## Decisions

Added to the decision log:

1. All time shows no comparison line at all, not `No earlier data to compare`: PRD 006 says All time has no comparison, and that message is about data not going back far enough.
2. An unchanged spend reads `no change from ...`; the percentage is rounded halves away from zero and shown (even 0%) whenever the previous spend is above 0: the page contract words only up and down.
3. A timeframe with no spending keeps the total card and comparison, with the empty message where the reports go: the fall from the previous timeframe is still useful.
4. The category form has a `noscript` Apply button and its own select markup with the colour dot, not the `category_select` macro: it must work without JavaScript, and the macro is built for edit forms.
5. `reporting` and `reporting-phone` are added to the screen tests although they have no mockup: design standard section 8 names them and QA needs the screenshots.
