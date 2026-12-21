# Task Plan — T020: Insights page, ranking, and the fees and interest rule

Task: T020
Run: RUN-2026-12-21-T020-PLAN
Date: 2026-12-21

## Goal

Add the Insights page (`/insights?month=YYYY-MM`) for the selected month: a ranked list of recommendations with the total potential saving at the top, built on a pure rule framework in `domain/insights.py`. This task delivers the framework (ranking, total, thresholds), the first rule (fees and interest, with its pay-in-full tip), the "under 3 months of data" message, linked transactions, and the `compact_money` filter that every later F7 task uses. Later tasks (T021 to T024) add their rules into the same framework.

## Acceptance Criteria

PRD acceptance tests turned on (skip decorator deleted, nothing else changed): AT-066 (`test_f07_fees_and_interest_with_the_pay_in_full_tip`), AT-067 (`test_f07_less_than_three_months_of_data_limits_the_recommendations`), AT-072 (`test_f07_insights_show_amounts_in_the_account_currency`).

1. `GET /insights` requires login (same redirect as the dashboard). `?month=` that is malformed, unknown or out of range shows the latest month with data (same `clamp_month` behaviour as the dashboard). The default is the latest month with data. The nav item "Insights" is active and the shared month picker links to `/insights?month=...`, next disabled on the latest month.
2. An empty database shows an empty state (icon, title, one sentence, "Import statements" button to `/import`), with no month picker and no total.
3. Fees rule: in the selected month, every purchase that is in the Fees & Interest category, or whose original description contains (case-insensitive) `INTEREST`, `LATE FEE`, `OVERLIMIT`, `FOREIGN TRANSACTION FEE`, `INTL TRANSACTION FEE` or `CASH ADVANCE`, is listed under one "fees and interest" recommendation with its amount. With `INTEREST CHARGED 42.18` the recommendation text shows `$42.18` and the tip containing "in full". The rule still works when the Fees & Interest category has been renamed or deleted (keyword match only).
4. Saving of the fees recommendation = the 12-month total (purchases minus refunds, repayments ignored) of the same matching transactions, for the 12 months ending at and including the selected month. If that total is not positive, there is no recommendation. The tip is tied to what was found: interest gives the pay-in-full tip, foreign/international fees give the no-foreign-fee-card tip, any other match (late fee, overlimit, cash advance, category only) gives a general "pay on time and stay under your limit" tip; several kinds show each tip once.
5. Ranking: `rank()` sorts by saving descending, entries without a saving last, ties by kind then key. `total_saving()` sums the savings. PRD example: $1,080, $660, $24 list in that order, total $1,764/year. The page shows the total at the top (`insights-total`) as `$N/year` equal to the sum of the listed savings, only when at least one listed recommendation has a saving.
6. Under 3 months of data: when fewer than 3 calendar months with transactions exist up to and including the selected month, the page shows `Import at least 3 months of statements for recommendations` and runs only the rules that need no history (fees). With 3 or more, the message is absent. (Rules needing history arrive in T021 to T023 and plug into the same switch.)
7. Each recommendation has a collapsed `<details>` list of the transactions behind it (date, description in mono, amount with the full `money` filter); each row links to `/transactions?month=YYYY-MM&q=<description>` (URL-encoded) for that transaction's own month.
8. `compact_money` filter: whole amounts without cents (`$1,080`, `$90`, `$630`), others with cents (`$371.76`), negatives with the real minus sign, zero-decimal currencies unchanged (`¥1,235`). Savings use it with `/year`; the fees month total and transaction amounts use `money`.
9. All amounts are in the account currency (AT-072: `£42.18`).
10. Sections: the page shows the ranked list card. With no recommendation for the month the card shows one muted line (`No recommendations for this month.`). No placeholder cards for rules not yet built.
11. The page matches `insights.png` / `insights-phone.png` for the sections that exist, tokens only, no inline styles or scripts; `factory/validate screens` renders `insights` and `insights-phone`.
12. `Site.insights(month)` in `tests/support/site.py` is implemented with the `data-testid`s `recommendation`, `recommendation-title`, `recommendation-saving`, `insights-total`, `insights-section-empty`.
13. `factory/validate all` passes.

## Design

### UI (`insights/index.html`, extends `frame.html`)

- Header: `<h1>Insights</h1>`, muted subtitle `Where your credit card spending could come down.`, month picker on the right (macro `month_picker`, as the dashboard). Content width 1200 px (frame default, as the dashboard); phone single column, 16 px gaps.
- Total card (only when total > 0): label `Potential saving`, big `<b data-testid="insights-total">$1,764/year</b>` (`--text-3xl`), muted line "Estimated from your own transactions. Nothing leaves this server."
- If under 3 months: an info/muted callout (`alert` style, info tokens) with the exact text `Import at least 3 months of statements for recommendations`, placed under the header.
- Ranked list card, heading `Recommendations`, one `<article data-testid="recommendation">` per item, mockup's amber-soft rounded block style:
  - icon in a circle (reuse a trending icon from `macros/icons.html`; add a `lightbulb`/`trend` icon only if missing), title `<h3 data-testid="recommendation-title">`, detail line (tip) muted, saving on the right `<span data-testid="recommendation-saving">$504/year</span>` (omitted for entries without a saving), badge text "estimated saving" as `sr-only`/hint.
  - `<details>` summary `N transactions` (min 44 px touch target on phone); inside, a list/table of rows: `<time>` date via `date` filter, description in `font-mono` linked to `/transactions?month=...&q=...`, amount (`money`, right-aligned, `tabular-nums`). On phone rows stack as a list.
- Empty list: `<p data-testid="insights-section-empty" class="text-ui-muted">No recommendations for this month.</p>`.
- Empty database: `macros/empty_state` (`icon "upload-doc"`, title `No insights yet`, text `Import your credit card statement PDFs and recommendations will appear here.`, button `Import statements` to `/import`). Month picker hidden.
- Colours only from tokens (`ui-warning-soft`, `ui-warning`, `ui-border`, `ui-muted`, `ui-accent`); amounts `tabular-nums`; focus rings come from the base styles.

### Money wording

- `compact_money(amount_minor, currency_code)` in `web/formatting.py`: if `amount_minor % 100 == 0` or the currency has 0 decimals, format as whole units through `format_money` with a zero-decimals path; otherwise `money(...)`. Registered as a Jinja filter in `web/templating.py`.
- Because services must not format money, `Recommendation.title` and `detail` are templates with named placeholders and a parallel `amounts` mapping, rendered by a Jinja filter `insight_text(text, amounts, currency)` in `web/formatting.py`. Placeholder `{name}` is formatted with `money`, `{name:compact}` with `compact_money`. Example: `You paid {month_total} in fees and interest this month`. Uses `string.Formatter` subclass, no `eval`. Output goes through Jinja autoescape (never `|safe`).

### Data model

No schema change, no migration. Read-only queries over existing `transaction` and `category` tables.

### Routes

- `GET /insights` (`web/routes/insights.py`, `APIRouter`, included in `app.py`). Query `month`. Calls `insights.insights_for_month(session, month)` and `imports.display_settings(session)` (as the dashboard does) and renders `insights/index.html` with `active="insights"`, `selected_month`, `report`, `currency`, `date_format`, `links`. Login is enforced by the existing auth gate. No POST routes in this task, so no CSRF work.

## Approach

Pure rule framework in `domain/`, SQL in one small repository, one service that assembles the report, one thin route and template. This follows ADR-002 (domain pure, services with a `Session`, web without db imports) and mirrors how the dashboard is built (`clamp_month`, `MonthPicker`, `month_bounds`).

Files:

- `src/spend_tracker/domain/thresholds.py`: add constants (PRD names in comments). Wired now: `FEE_KEYWORDS` (the six keywords), `FEES_WINDOW_MONTHS = 12`, `INSIGHTS_MIN_MONTHS = 3`. Declared, unused for now (comment "used by T021 to T023"): `CREEP_PERCENT = 20`, `CREEP_MIN_MINOR = 2000`, `SUBSCRIPTION_WINDOW_MONTHS = 4`, `SUBSCRIPTION_MIN_MONTHS = 3`, `SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT = 10`, `SUBSCRIPTION_NEW_MONTHS = 3`, `SMALL_PURCHASE_MIN_COUNT = 8`, `SMALL_PURCHASE_MAX_MINOR = 2500`, `RISER_COUNT = 3`, `RISER_MIN_INCREASE_MINOR = 3000`, `BUDGET_SUGGEST_PERCENT_BELOW = 10`, `BUDGET_SUGGEST_AVERAGE_MONTHS = 3`, `BUDGET_ROUND_MINOR = 1000`. These must not clash with existing `RECURRING_*`/`PRICE_CHANGE_PERCENT` flag constants.
- `src/spend_tracker/domain/insights.py` (new, pure): `InsightKind(StrEnum)` with the seven kinds (`creep`, `subscriptions`, `price_rise`, `small_purchases`, `fees`, `risers`, `budgets`; only `fees` produced now); `@dataclass(frozen=True, slots=True) Recommendation(kind, key, title, detail, amounts: tuple[tuple[str, int], ...], saving_minor: int | None, transaction_ids: tuple[int, ...])`; `rank(items) -> list[Recommendation]` (key `(saving is None, -(saving or 0), kind, key)`); `total_saving(items) -> int`; `FeeCharge` dataclass (id, date, description, amount_minor, type, in_fee_category); `fee_kinds(description) -> set[FeeKind]` (interest / foreign / other) using `FEE_KEYWORDS` case-insensitively; `fees_recommendation(month_charges, window_total_minor) -> Recommendation | None` building title, tip detail and key `fees`. `enough_history(months_with_data) -> bool`.
- `src/spend_tracker/db/repositories/insights.py` (new): `months_with_data_until(session, after) -> int` (distinct `strftime('%Y-%m', date)` with `date < after`, count); `fee_candidates(session, first, after, keywords, category_id) -> list[row]` selecting id, effective date, original description, amount, type, category_id for purchase and refund rows in range where `category_id == fees_id` or `upper(original_description)` contains any keyword (`.contains(kw, autoescape=True)`, ORed). All aggregation window-limited in SQL; rows returned are few.
- `src/spend_tracker/services/insights.py` (new): dataclasses `LinkedTransaction(id, date, description, amount_minor, month)`, `InsightItem(recommendation, transactions)`, `InsightsReport(has_any_transactions, month, picker, items, total_saving_minor, months_of_data, enough_history)`. `insights_for_month(session, month) -> InsightsReport`: empty DB gives an empty report; resolve month with `tx_queries.month_range` + `clamp_month`; build `MonthPicker` as the dashboard does; count months of data; look up the Fees & Interest category id by `name_key == DEFAULT fees name lower()` (may be None); run rules: always the no-history group (fees), the history group only if `enough_history` (empty list now, a documented extension point); rank; total. Reads only, no commit. Logs counts only.
- `src/spend_tracker/web/formatting.py`: `compact_money`, `insight_text`. `web/templating.py`: register both filters.
- `src/spend_tracker/web/routes/insights.py` (new) and `app.py` (`include_router`). Link helper dataclass for month links (`/insights?month=...`) and the transactions link (`urlencode`).
- `src/spend_tracker/web/templates/insights/index.html` (+ `_recommendation.html` partial include). Reuse macros `month_picker`, `empty_state`, `icon`.
- `tests/support/site.py`: implement `insights()` (GET `/insights`, optional `month` param, assert 200; build `Insights(text, total_saving, recommendations)` from the testids; `Recommendation.text` is the element's full text, which includes the collapsed transaction list). Remove the "pending" wording only for this method; leave `dismiss_subscription`, `set_budget`, `suggest_budgets` pending.
- `tests/acceptance/test_f07_insights.py`: delete only the `@pytest.mark.skip(reason=PENDING_RULES)` decorator on the three target tests. `PENDING_RULES` still used by other tests, so the constant stays.
- `tests/screens/test_screens.py`: remove `insights` and `insights-phone` from `PENDING`, add to `DELIVERED` (`"/insights"`) and to a seed group that imports the design history plus a November `INTEREST CHARGED` row so the screen shows the card with content.
- Nav: already has Insights with the month carry-over; no change expected (verify `nav.html` link and active highlight only).

No pack stages (`factory/packs/` is not used by this task).

## Slices

1. Thresholds and pure domain: constants, `domain/insights.py` (`rank`, `total_saving`, fee keyword detection, `fees_recommendation`, `enough_history`) with unit tests.
2. `compact_money` and `insight_text` filters with unit tests; register in `templating.py`.
3. Repository `db/repositories/insights.py` and service `services/insights.py` with unit tests on the in-memory session.
4. Route, `app.py` wiring, templates (empty state, under-3-months callout, total card, recommendation list with `<details>`), integration tests.
5. `Site.insights()` driver; enable AT-066, AT-067, AT-072 (delete skip decorators only).
6. Screens: enable `insights` and `insights-phone`; run `factory/validate screens` and compare with the mockups.
7. `factory/validate all`.

## Test Plan

Unit (`tests/unit/`):
- `test_insights_domain.py`: ranking with the PRD example ($1,080, $660, $24 in order; total 176400 minor); ties ordered by kind then key; `None` saving last; empty list total 0; each fee keyword matches (parametrised, lower, upper and mixed case); a non-matching description does not; the category match without a keyword; tip selection per kind (interest gives the "in full" tip, foreign/international gives the no-foreign-fee tip, late fee/overlimit/cash advance/category-only gives the general tip, combinations list each once); `enough_history` boundary at 2 and 3.
- `test_formatting.py` (extend or new): `compact_money` for AUD (`108000` gives `$1,080`, `9000` gives `$90`, `63000` gives `$630`, `37176` gives `$371.76`), GBP (`4218` gives `£42.18`, `5000` gives `£50`), JPY (`123456` gives `¥1,235`), negative with real minus; `insight_text` fills `{x}` with `money` and `{x:compact}` with `compact_money`, and passes unknown text unchanged.
- `test_insights_service.py` (in-memory session via `db_session`/`builders`): fees in the month listed with amounts; 12-month window sums months month-11..month and excludes the 13th month back and later months; refunds reduce the total; repayments never count; category-only match when the description has no keyword; renamed or deleted Fees & Interest category falls back to keywords; month with only a refund gives no recommendation; fewer than 3 calendar months gives `enough_history` False and still returns fees; exactly 3 months gives True; months with gaps count calendar months with data, not the span; empty database gives an empty report; malformed or out-of-range month clamps to latest.

Integration (`tests/integration/test_insights_routes.py`, `client` fixture, `Site`/builders):
- Unauthenticated `GET /insights` redirects to login (same as the dashboard).
- `?month=banana`, `2030-01`, `2026-09` (before first data) and `all` render the latest month label.
- Empty database shows the empty state, import button, no month picker.
- Month picker links point at `/insights?month=...`; next is disabled on the latest month; nav "Insights" link carries the month.
- Linked transaction rows link to `/transactions?month=YYYY-MM&q=<encoded description>` for each row's own month, and following that link lists the transaction.
- Page has no inline `style=` or `<script>` bodies (as the dashboard test does) and descriptions are HTML-escaped.
- Under-3-months message appears, and does not appear with 3 months of data.

Acceptance: AT-066 (fees text with `$42.18` and "in full"), AT-067 (message shown, fees still listed, no creep recommendation), AT-072 (`£42.18` with currency GBP) go from pending to active with decorators deleted and assertions unchanged. The ranking test `test_f07_recommendations_are_ranked...` stays pending (T021/T022).

Screens: `insights` and `insights-phone` render through `factory/validate screens`; visually compare with the PNGs for the sections that exist.

## Risks

- Spec text says the service must not format money, but PRD titles embed amounts. Mitigated by placeholder text plus `amounts` rendered in the template; later rules reuse it. If T021 prefers another shape, it only touches `Recommendation` building and the filter.
- Case-insensitive matching in SQLite: `upper()` is ASCII only, fine for the English keywords. A very common word like `INTEREST` can match a merchant name (e.g. "EXAMPLE INTEREST GROUP"); that follows the PRD rule and is accepted.
- The design dataset has no fees row, so the screens test needs the extra seeded row to avoid an almost-empty screenshot; keep the seed local to the screens test.
- Mockup shows sections owned by T021 to T023; the screenshot will intentionally differ in those areas until they land.
- `tests/support/site.py` Recommendation `find` searches title plus text; the transaction list sits inside the recommendation element so descriptions are found, as AT-066 and AT-067 need.

## Decisions

1. Render only the sections that exist (ranked list and total) and no placeholder cards for rules from T021 to T023 — placeholders would say "nothing to show" for features not built and would break the dashboard-style "not part of this milestone" convention.
2. Fee matching uses the original (printed) description and counts purchases as charges; refunds subtract from the 12-month total; repayments are ignored — consistent with the report spend definition (purchases minus refunds, repayments never count).
3. Fees & Interest category is found by its default name (`name_key` of the DEFAULT_CATEGORIES `fees_interest` entry), and may be absent; the keywords always apply — categories have no stable key column and the PRD requires the rule to survive a rename or delete.
4. The 12-month saving window is the selected month plus the 11 before it (whole months, 12 in total) — the task fixes "whole months of 12", and "ending at the selected month" includes it.
5. No recommendation when the month has no matching purchases or the 12-month net total is not positive — a saving of zero or less is not a recommendation.
6. Tips by kind: interest gives the pay-in-full tip, foreign and international fees give the no-foreign-fee-card tip, anything else gives a general pay-on-time tip — PRD names only the first two, and the task says the tip is tied to the kind found.
7. "Months of data" is the count of distinct calendar months containing transactions up to and including the selected month (gaps do not count) — the task says "calendar months with transactions".
8. `Recommendation` carries `amounts` and placeholder text, rendered by a `insight_text` filter, rather than embedding formatted money — keeps services free of presentation while allowing PRD titles such as "$90 (45%) above".
9. Unused rule thresholds are declared now with PRD names but not wired, with distinct names from the Feature 5 flag constants (`RECURRING_*`, `PRICE_CHANGE_PERCENT`) — the task asks for all seven rules' constants in one place.
10. An empty database shows an empty state with an Import button and no picker; with data but no recommendation the list card shows one muted line — matches the empty-state component and the "one muted line" rule.
11. Screens test seeds the design history plus a November `INTEREST CHARGED` row for the insights screens — gives the ranked list content to compare against the mockup's card styling.
