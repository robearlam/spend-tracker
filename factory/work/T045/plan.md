# Task Plan — T045: Timeframes on the Transactions page

Task: T045
Run: RUN-2026-12-24-T045-PLAN
Date: 2026-12-24

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

On the Transactions page the user can show a week, month, year, all time or a custom date range, with the count and spend covering the whole timeframe. The menu still opens the latest month, and existing `?month=YYYY-MM` and `?month=all` addresses list what they list today.

## Acceptance Criteria <!-- required -->

Acceptance tests turned on: AT-140 to AT-145 (the six tests in `tests/acceptance/test_f06_timeframes.py`). AT-003, AT-004, AT-044, AT-045 to AT-050 and AT-110 pass unedited.

1. A `<nav>` with test id `timeframe-picker` holds five links, in order `Week`, `Month`, `Year`, `All time`, `Custom range`. The current kind has `aria-current="page"`. It is absent when there are no transactions.
2. `/transactions`, `?month=YYYY-MM` and `?month=all` list the same rows as today. A month that is unknown or outside the data shows the latest month.
3. Week is Monday to Sunday, labelled `<first> – <last>` (en dash, spaces) in the account's date format. Year is labelled `2026`, month `November 2026`, all time `All time`.
4. Week, Month and Year show `‹ label ›` (`month-picker`, `month-label`, `month-prev`, `month-next`). An enabled arrow is a link. A disabled one has `aria-disabled="true"` and no `href`. Accessible names are `Previous week`/`Next week`, and the same for month and year. Arrows step one period and are disabled at the first and last period with data.
5. All time shows the label and no `month-prev` or `month-next` element. Custom range shows no arrows and no label.
6. Each picker link targets the period containing the last day of the one shown (all time: the last date with data). If that period has no visible transaction, it targets the period of the nearest earlier transaction, else of the first one. Search and filters are ignored for this.
7. A week or year wholly before the data shows the first one with data, wholly after it the last. An unusable `week` or `year` value shows the latest one. A period inside the data with no rows is shown empty.
8. Custom range is a GET form to `/transactions` with required date inputs `from` and `to` (both inclusive), hidden `shown_from` and `shown_to`, the set filters as hidden fields, and a button `Show`. It is prefilled with the days of the range listed. The `Custom range` link carries the first and last day of the timeframe shown (all time: of the data).
9. `to` before `from`, with a usable shown range, answers 200, shows `The end date must be on or after the start date`, keeps the typed values in the inputs and lists the shown range. A missing or unusable date lists the shown range with no message. With no usable shown range the page is the latest month's view.
10. An empty week, year or custom range says `No transactions in this timeframe`. An empty month keeps `No transactions in <Month YYYY>`. A filtered empty list keeps `No transactions match` with `Clear filters`, which keeps the timeframe.
11. Search, category and type stay on across picker links, arrows and the range form. Count and spend cover the whole timeframe with the filters. Pages stay at 50.
12. Filters, clear, paging and the edit drawer's `next` carry the timeframe's parameters. The navigation carries `?month=` only in month view.
13. `list_transactions` only gains keyword-only arguments with defaults. Period logic has table-driven unit tests, including month ends, year ends and leap years.
14. Works at phone width (targets at least 44 x 44 px, no horizontal page scroll), in light and dark, without JavaScript, with no CSP errors.

## Design <!-- required -->

### Address (route `GET /transactions`)

| Parameter | Meaning |
|---|---|
| `month=YYYY-MM`, `month=all` | as today |
| `week=YYYY-MM-DD` | any day of the week wanted; links always write the Monday |
| `year=YYYY` | calendar year |
| `from=YYYY-MM-DD`, `to=YYYY-MM-DD` | custom range, both included |
| `shown_from`, `shown_to` | sent only by the range form: the range listed when it was submitted |

Precedence: `from` or `to` present (even empty) means custom, else `week`, else `year`, else `month`. There are no new routes and no schema change.

### `domain/periods.py` (pure)

- `class PeriodKind(StrEnum)`: `WEEK`, `MONTH`, `YEAR`, `ALL = "all"`, `CUSTOM`.
- `@dataclass(frozen=True, slots=True) class Period`: `kind`, `start: date`, `end: date` (day after the last), property `last`.
- `parse_day(text) -> date | None`: exactly `YYYY-MM-DD`, ASCII digits, a real date, year 1 to 9998 (so `end` never overflows). `date.fromisoformat` alone is too lenient.
- `parse_year(text) -> int | None`: exactly four ASCII digits, 1 to 9998.
- `requested_kind(month, week, year, date_from, date_to) -> PeriodKind`: the precedence above.
- `period_containing(kind, day) -> Period` for week, month (use `months.month_bounds`) and year.
- `custom_period(first, last) -> Period | None`: None when either is None or `last < first`.
- `previous_period(p)`, `next_period(p)`: `period_containing` of `start - 1 day` and of `end`.
- `clamp_period(p, first, last) -> Period`: `p.end <= first` gives the period of `first`; `p.start > last` gives the period of `last`; else `p`.
- `period_params(p) -> tuple[tuple[str, str], ...]`: `(("week", monday),)`, `(("month", "YYYY-MM"),)`, `(("year", "YYYY"),)` or `(("from", ...), ("to", ...))`. All time is `(("month", "all"),)`.
- `period_label(p, date_format) -> str`: week (two `dates.format_date` joined by ` – `), month (`November 2026`), year.

Move the month names from `web/formatting.py` to `domain/months.py` as `MONTH_NAMES`, and import them back in `formatting.py`.

### `services/transactions.py`

`list_transactions` keeps its parameters and gains keyword-only `week`, `year`, `date_from`, `date_to`, `shown_from`, `shown_to` (all `str | None = None`).

`TransactionList` gains `timeframe: TimeframeView | None` (None only with no data). `month` is set only in month view. `all_months` is True only for all time (it is no longer `chosen is None`). `picker` is as today for month and all time, and None for week, year and custom.

`TimeframeView` (frozen dataclass):

- `kind: PeriodKind`
- `period: Period | None` (None for all time; T046 reads its `start` and `last`)
- `params`, `previous | None`, `next | None` (parameter tuples)
- `choices: tuple[tuple[PeriodKind, params], ...]` in picker order
- `from_value: str`, `to_value: str` (the range inputs: the listed days, or the typed text after an order error)
- `range_error: str | None`
- `label(date_format) -> str`: `All time`, or `period_label`; empty for custom

Resolution, with `first, last = queries.month_range(session)`:

- **Month:** `clamp_month(month, first, last)`, unchanged behaviour.
- **Week, year:** period of the parsed value, else of `last`, then `clamp_period`.
- **All:** no date range.
- **Custom:** `custom_period(parse_day(date_from), parse_day(date_to))`. If None: `range_error` when both parsed; list `custom_period(shown_from, shown_to)`. If that is None too, use the month view of `last` and drop the error.
- **Arrows:** previous only if `period.start > first`, next only if `period.end <= last` (week, month, year only).
- **Choices:** `anchor_end` is `period.end`, or `last + 1 day` for all time. For week, month and year: `target = period_containing(kind, anchor_end - 1 day)`; `found = queries.latest_date_before(session, target.end)`; the choice is `period_containing(kind, found or first)`. This gives `target` when it has data (even data after the anchor day), else the nearest earlier period, else the first. All time is `month=all`. Custom is `period.start`..`period.last`, or `first`..`last` for all time.
- The filter is `date_range=(period.start, period.end)` or None.

`domain/errors.py`: add `DateRangeError(SpendTrackerError)` with the message above; the service puts its `message` in `range_error`.

`db/repositories/transactions.py`: add `latest_date_before(session, before: date) -> date | None` (`max(date)` where `VISIBLE` and `date < before`). `TransactionFilters` is unchanged.

### Route and links (`web/routes/transactions.py`)

- Add `week`, `year`, `date_from` (alias `from`), `date_to` (alias `to`), `shown_from`, `shown_to` query parameters and pass them through.
- `Links`: URLs are timeframe params, then `q`, `category`, `type`, `page`. `to(params)` (first page, filters kept; used by arrows and picker), `page(n)`, `cleared()`. Remove `month()` and `_month`.
- `current_url = links.page(listing.pagination.page)` when `listing.timeframe` is set, replacing the raw request URL.
- `selected_month` stays `listing.month or ""`.

### UI (`transactions/index.html`, no mockup: design standard section 7)

- Header: title and `Show hidden` on the left. On the right a column (stretched on phones): the picker, then the period control for the current kind.
- Picker: a segmented row (`rounded-lg border border-ui-border bg-ui-surface shadow-sm`, `flex flex-wrap`), links `min-h-11 md:min-h-9`, current one `bg-ui-accent-soft text-ui-accent-text`, the standard focus ring.
- `macros/month_picker.html`: add `unit="month"` (arrow names), `arrows=True` (False renders the label only, for all time) and `wide=False` (week: `md:w-72` in place of `md:w-57.5`, so the two dates are not truncated). Dashboard and Insights calls stay as they are.
- Custom range: a form with visible labels `From` and `To`, `<input type="date" required>` using `control_class`, and a secondary button `Show`; wraps on phones. The error is shown under it in `text-ui-danger` (or the existing error alert macro) with `role="alert"`. Check that the date inputs are legible in dark mode.
- Filter form: give it `id="list-filters"`. Put the hidden timeframe inputs **outside** the `<form>` element, after it, with `form="list-filters"`, for every kind. Only the range form may contain inputs named `from`/`to` inside a form whose action is `/transactions`; the test driver requires exactly one. The range form comes first in the document.
- Empty state for week, year and custom: heading `No transactions in this timeframe`, text `Pick another timeframe to see its payments.`
- No JavaScript changes.

## Approach <!-- required -->

Follow ADR-013: a pure period module, the existing `date_range` filter, and the existing two aggregate queries for any range. All resolution is in the service; the route only passes strings and builds URLs; the template renders links and plain GET forms, so nothing needs JavaScript.

Files: `domain/periods.py` (new), `domain/months.py`, `domain/errors.py`, `db/repositories/transactions.py`, `services/transactions.py`, `web/formatting.py`, `web/routes/transactions.py`, `web/templates/transactions/index.html`, `web/templates/macros/month_picker.html`, `CHANGELOG.md`, and the tests below.

## Slices <!-- required -->

1. `domain/periods.py`, the `MONTH_NAMES` move, `tests/unit/test_periods.py`.
2. `latest_date_before`, `DateRangeError`, the service's arguments and `TimeframeView`, service unit tests, additions to `test_hidden_equivalence.py`.
3. Route parameters and `Links`, the macro arguments, the template (picker, period control, empty states, filter inputs).
4. Range form and its error.
5. Integration and browser tests; enable AT-140 to AT-145; `CHANGELOG.md` under Unreleased, Added: choose a week, month, year, all time or a custom range on the transactions list.
6. `factory/validate all`; look at the `transactions` and `transactions-phone` screens.

## Test Plan <!-- required -->

**Unit, `tests/unit/test_periods.py`** (parametrized; criteria 3, 7, 13): week containing a day (Sunday, Monday, across a year end); month bounds (February 2024 and 2026, December); year bounds (leap year); previous and next of each kind across boundaries; `parse_day` and `parse_year` rejects (`20261101`, `2026-02-29`, `9999-12-31`, empty, non-ASCII digits); `requested_kind` precedence; `custom_period` (one day, reversed); `clamp_period`; params; labels in all three date formats.

**Unit, `tests/unit/test_transactions_service.py`** (criteria 4, 6, 7, 9, 11): existing tests pass unedited; week, year and custom rows, count and spend; arrows at first and last period; choice targets (period has data; empty falls back earlier; nothing earlier falls forward; the case where the anchor's year has data only after the anchor day stays on that year); choices ignore filters and hidden rows; custom error, missing date, no shown range; `timeframe` is None with no data.

**Integration, `tests/integration/test_transactions_routes.py`** (criteria 1, 2, 4, 5, 8 to 12):

- Update only the month-picker checks: the all-time label becomes `All time`, and `test_all_months_disables_both_arrows` becomes "all time has no arrows".
- Add: picker links and `aria-current`; arrow hrefs and `aria-label` for week and year; disabled arrows have no `href`; range form fields; error page with typed values and 200; each empty message; `Clear filters` and `rel="next"` keep `week`/`year`/`from`/`to`; edit link `next` carries the timeframe; nav links carry no month in week, year and custom views; `?week=banana`, `?year=9999`, `?from=9999-12-31&to=9999-12-31` answer 200; empty database with `?year=2026` shows the import empty state.

**Integration, `test_hidden_equivalence.py`:** add a week view, a year view and a custom view to the compared reads (`latest_date_before` is a new visible-only read).

**Browser, `tests/integration/test_transactions_browser.py`** (criteria 11, 14): at 390 px, choose Year then Custom range, submit a range, change the Type filter and check the range stays; no horizontal scroll; no console CSP errors. One test function uses one context.

**Acceptance:** delete the six `skip` decorators; also delete the then-unused `import pytest` and `PENDING` so lint passes. No assertion changes. `factory/validate test` covers AT-003, AT-004, AT-044 to AT-050 and AT-110.

## Risks

- A second form with action `/transactions` containing a `from` input breaks the driver's `custom_range`; keep the filter form's timeframe inputs outside it.
- Another `<a>` with the exact text `Week`, `Month`, `Year`, `All time` or `Custom range` earlier on the page would mislead the driver.
- `aria-label` and label changes to the shared macro must not alter Dashboard or Insights output.
- Changing `current_url` alters the `next` value on the default page; existing tests match only its `/transactions` prefix.

## Decisions

- `list_transactions` also takes keyword-only `shown_from` and `shown_to` (ADR-013 names only four new arguments): the fallback for a refused range belongs in the service, not the route.
- An unusable `week` or `year` value shows the latest week or year with data; years above 9998 count as unusable: matches the month fallback and avoids date overflow.
- With no usable shown range, a bad custom range gives the plain latest-month view with no error: the month view has no range inputs, and only a hand-typed address gets there.
- A refused range answers 200, not 400: it is a GET page that still lists rows, and the test driver expects 200.
- The filter form's timeframe parameters are linked by the `form` attribute from outside it: only the range form then holds `from` and `to`.
- The edit `next` is the canonical address of the listed page, not the raw request URL: it always carries the timeframe and drops `shown_*` and refused values.
- The range button reads `Show`, and custom range has no `month-label`: `Apply` is taken by T046's bulk bar, and the date inputs already show the range.
