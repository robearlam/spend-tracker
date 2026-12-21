# Task Plan — T023: Budgets and suggested budgets

Task: T023
Run: RUN-2026-12-21-T023-PLAN
Date: 2026-12-21

## Goal

The user can give any category an optional monthly budget on the Categories & Rules page (saved
inline on blur), see over-budget categories on the Insights Budgets card and in the dashboard's
category table and Budgets stat card, and press "Suggest budgets" to get editable starting amounts
(10% below the 3-month average, rounded to the nearest $10) that are saved only when the user
presses Save. Deleting a category removes its budget; renaming keeps it.

## Acceptance Criteria

PRD acceptance tests turned on: **AT-068** (`test_f07_over_budget_category_is_highlighted`) and
**AT-069** (`test_f07_suggest_budgets_proposes_ten_percent_below_the_three_month_average`) in
`tests/acceptance/test_f07_insights.py`: delete the `@pytest.mark.skip(reason=PENDING_BUDGETS)`
decorators only (and the then-unused `PENDING_BUDGETS` constant if ruff flags it; no assertion
changes).

1. Storage: a `budget` table (`id`, `category_id` UNIQUE FK `ON DELETE CASCADE`, `amount_minor`
   positive integer) from a new Alembic revision `0009`; the ORM model matches it (the migration
   comparison test stays green).
2. Set, change, clear: on `/categories` every category row (Other too) has an amount field.
   Typing `600` and leaving the field saves a budget of 60000 minor; typing a new value replaces it;
   emptying the field removes it. Plain form posts (no JS) work the same, with a 303 to the page.
3. Validation, same rules as other amounts: positive, at most `MAX_AMOUNT_MINOR`, at most two
   decimals, thousands commas allowed. Errors appear in the field's hint line: `Enter an amount
   greater than zero` and `Amount is too large` (the wording the transaction edit already uses).
   A refused value changes nothing and the field keeps what the user typed. Status 400.
4. Over budget means month spend strictly greater than the budget: spend equal to budget is not
   over; one minor unit more is over. Spend is the dashboard's spend (purchases minus refunds,
   repayments excluded, effective columns). A negative month total is never over and shows an empty
   bar.
5. Insights Budgets card (all months, including under 3 months of data): one row per budgeted
   category in category order with colour dot, name, an 8 px bar (teal under, amber over, width
   `min(spend / budget, 100)` percent set by `app.js` from `data-percent`, no `style=`), and text
   `<spend> of <budget>` plus either `<amount> left` or `<amount> over budget`. Over-budget rows
   have the amber-soft background and use the words "over budget". Amounts use compact money, so the
   PRD example reads `$80 over budget`. No budgets: one muted line with a link to Categories & Rules.
6. Dashboard: the category table gets a Budget column showing `of $900`, `$80 over budget` or `—`
   per row, over-budget rows with amber-soft background (phone: the words appear under the name, as
   in the mockup). The fourth stat card becomes Budgets: big text `N over budget` (N >= 1), `On track`
   (budgets exist, none over) or `No budgets set` with a link to Categories & Rules. The Transactions
   count card is removed; its numbers (`143 transactions`, `including 1 repayment`) move into the
   Transactions card header.
7. The dashboard and Insights list exactly the same over-budget set for the same month (both read
   one shared service function).
8. Suggest budgets: a "Suggest budgets" control on the Budgets card opens the card in suggest mode
   (`/insights?month=...&suggest=1`, works without JS). Each category with a positive 3-month total
   gets a row with its proposal and an editable amount field; nothing is saved until Save budgets is
   pressed; Cancel returns. Proposal = 90% of (total spend of the 3 calendar months ending with the
   selected month, divided by 3), rounded half-up to a multiple of $10. The PRD example (average
   $700) proposes `$630`. Categories whose total is zero or negative, or whose proposal rounds to
   $0, get no row. The proposal replaces nothing until saved; an existing budget is shown as the
   row's "current" value.
9. Saving suggestions: blank rows are skipped (not cleared); any invalid row refuses the whole save
   with 400, keeps every typed value and shows the message under the bad field.
10. Deleting a category deletes its budget in the same unit of work and commit; renaming keeps it.
11. Every new route needs login (303 to `/login`) and CSRF (403 without a token).
12. Layout matches `categories.png`, `insights.png`, `dashboard.png` and the phone mockups
    (`insights-phone.png`, `dashboard-phone.png`). No inline `style=`, no hex colours.
13. `factory/validate all` passes.

## Design

### UI

- **Categories & Rules** (`templates/categories/index.html`): the Categories card head gets the
  muted `Monthly budget is optional` on the right; the column header row gets `Budget` between Name
  and the actions. Each row gets a budget cell (new partial `categories/_budget_cell.html`,
  `id="budget-{{ id }}"`): a small form with a currency-symbol prefix, a right-aligned text input
  (`inputmode="decimal"`, `data-testid="budget-input"`, `aria-label="Monthly budget for <name>"`,
  placeholder `—`, value as plain number `900` or `900.50`), a hint line below for errors (reuse
  `hint_line`/`control_error_class` from `macros/field.html`) and a visually hidden Save button so
  Enter works without JS. HTMX attributes on the form: `hx-post="/budgets/{id}"`,
  `hx-trigger="change"` (fires on blur after an edit), `hx-target="#budget-{id}"`,
  `hx-swap="outerHTML"`. Row layout on phone keeps 44 px touch targets (wrap onto its own line
  under the name if needed).
- **Insights** (`templates/insights/index.html`, new `insights/_budgets.html`): the two-column grid
  (`lg:grid-cols-2`) now always renders and holds "Above your usual" (only when `enough_history`)
  and the Budgets card. Card head: `Budgets` left; right side `Edit budgets` link to `/categories`
  plus a `Suggest budgets` secondary button-link (`data-testid="suggest-budgets"`).
  Row (`data-testid="budget-row"`, amber-soft background when over): dot + name left; right
  `$57.70 left` or `<span data-testid="budget-over">$86.75 over budget</span>` in amber; bar
  below (`<i data-percent="N">` in an 8 px track, `bg-ui-accent` or `bg-ui-warning`); under it
  muted `$842.30 of $900` (on desktop the mockup has it inline, on phone below; one markup, CSS
  reorders so each item appears once). Suggest mode replaces the rows with a form
  (`action="/budgets"`, CSRF, `next`=month URL): per suggested category a row
  (`data-testid="budget-suggestion"`) containing child testids `budget-suggestion-category`
  (name) and `budget-suggestion-amount` (the proposal as compact money, e.g. `$630`), and an
  editable `budget-input` (hidden `category_id`, `amount` prefilled in major units), then buttons
  `Save budgets` (primary) and `Cancel` (link back to the plain card). Empty suggestion list shows
  `No spending to base suggestions on yet.` Under 3 months of data the page note
  (`Import at least 3 months of statements for recommendations`) still shows; budgets and the
  suggest button still work (suggestions use whatever months exist, dividing by 3 regardless).
- **Dashboard** (`dashboard/index.html`, `macros/stat_card.html`): add macro `budget_stat(summary,
  currency)` replacing `count_stat` in the fourth slot (`max-md:hidden` like its siblings, as in
  `dashboard-phone.png`). Caption (amber): first over-budget category name (`+N more` when several)
  then muted ` · M on track`; with no budgets, a link `Set budgets →` to `/categories`. Category
  table gets a fourth column `Budget` (header `max-md:hidden`) with testid `category-budget`; an
  over-budget row also carries `data-testid="budget-over"` text `$86.75 over budget`. Row classes
  `bg-ui-warning-soft` when over. The Transactions card head shows
  `<n> transactions · including <r> repayment(s)` muted (testid `transaction-count`).
  Also remove the `M2 slot` comment for Budgets.

### HTTP routes and forms

New `web/routes/budgets.py` (router registered in `app.py`), all POST, all covered by the existing
CSRF middleware and auth gate:

| Route | Form fields | Success | Failure |
|---|---|---|---|
| `POST /budgets/{category_id}` | `amount` (text; blank = clear), `next` | HTMX: `_budget_cell.html` fragment 200; plain: 303 to `safe_next(next)` (a `/categories` URL) | invalid amount: 400, fragment (HTMX) or whole Categories page with the hint (plain); unknown category: 404 |
| `POST /budgets` | repeated `category_id`, repeated `amount` (parallel lists), `next` | 303 to `next` (an `/insights` URL, same-site check via `web/redirects.same_site_path` with default `/insights`) | any invalid row: 400, Insights page in suggest mode with every typed value, per-row error |

`GET /insights` gains query `suggest=1`; the route builds the suggestion list only then.
HTMX 4xx are not swapped by default: add to `app.js` a `htmx:beforeSwap` listener that sets
`event.detail.shouldSwap = true` (and `isError = false`) for a 400 whose triggering element is inside
a `[data-swap-errors]` form; mark the budget form with it.

### Data model

`budget`: `id` PK, `category_id` INTEGER NOT NULL UNIQUE FK `category.id` `ON DELETE CASCADE`,
`amount_minor` INTEGER NOT NULL (positive, enforced in the service, plus a
`CheckConstraint("amount_minor > 0")`). Model `Budget` in `db/models.py` using
`UniqueConstraint`/`mapped_column(unique=True)`. Migration `0009_create_budget.py`, `down_revision =
"0008"`, hand-reviewed; downgrade drops the table.

### Domain (new `domain/budgets.py`, pure)

- `BudgetStatus(budget_minor, spend_minor)` frozen dataclass with `over_minor` (`max(spend -
  budget, 0)`), `left_minor` (`max(budget - spend, 0)`), `is_over` (`spend > budget`),
  `percent` (`0` when spend <= 0; `100` when spend >= budget; otherwise
  `min(99, divide_rounded(spend*100, budget))`, so a full bar always means at or over budget).
- `suggest_budget_minor(three_month_total_minor) -> int | None`: `None` when total <= 0; otherwise
  `divide_rounded(total * (100 - BUDGET_SUGGEST_PERCENT_BELOW), BUDGET_SUGGEST_AVERAGE_MONTHS *
  100 * BUDGET_ROUND_MINOR) * BUDGET_ROUND_MINOR`; `None` if that is 0 (so $5 average, 4.50 after the
  cut, rounds to 0 and gets no suggestion, documented in the docstring). Uses the existing
  constants in `domain/thresholds.py` (already present: `BUDGET_SUGGEST_PERCENT_BELOW`,
  `BUDGET_SUGGEST_AVERAGE_MONTHS`, `BUDGET_ROUND_MINOR`; add none). `divide_rounded` rounds halves
  away from zero. 1000 minor is $10 or ¥10 (money is hundredths for every currency).
- `amount_text(minor) -> str`: `60000` -> `600`, `60050` -> `600.50`, for prefilled inputs.
- `domain/errors.py`: `InvalidBudgetError(field_errors)` is not needed; use a small
  `BudgetAmountError(SpendTrackerError)` carrying the message (`Enter an amount greater than zero`
  or `Amount is too large`), and `InvalidBudgetsError(errors: dict[int, str])` (category id to
  message) for the bulk save.

### Services (new `services/budgets.py`; no fastapi imports)

- `BudgetLine` dataclass: `category_id, name, colour_index, budget_minor, spend_minor, over_minor,
  left_minor, percent, is_over`.
- `budget_lines(session, spend_by_category: dict[int, int]) -> list[BudgetLine]`: reads `budget`
  joined to `category` ordered by `sort_order, id`, spend from the dict (missing = 0). Used by both
  the dashboard and Insights so both show one over-budget set.
- `set_budget(session, category_id, amount_text) -> int | None`: blank clears; else parse with
  `parse_amount_minor`, check `MAX_AMOUNT_MINOR`; upsert; one commit; unknown category raises
  `CategoryNotFoundError` before anything is written. Returns the saved minor amount or None.
- `save_budgets(session, entries: Sequence[tuple[int, str]]) -> int`: validate every non-blank
  entry first (collect errors by category id, raise `InvalidBudgetsError`), then upsert all and
  commit once; returns how many were saved. Unknown ids are an error for that row.
- `suggest_budgets(session, month) -> list[BudgetSuggestion]` (`category_id, name, colour_index,
  suggested_minor, current_minor | None`): window = `months_between(shift_month(month, -2), month)`;
  one call to `report_queries.spend_by_month_and_category(session, first, after)`; sum per category
  across the window; `suggest_budget_minor`; categories in `sort_order`. Selected month is
  clamped like the rest of the page by the caller.
- `budget_amounts(session) -> dict[int, int]` (category id to minor) for `list_categories`.
- Log counts and ids only (`logger.info("Budget saved: category %d", id)`), never amounts.
- `services/categories.py`: `CategoryRow` gets `budget_minor: int | None = None` (last field, default
  keeps `add_category`'s positional call valid); `list_categories` fills it; `_remove_budgets`
  deletes the category's `budget` row through `db/repositories/budgets.py` (`delete_for_category`)
  before `session.delete(category)`, inside the existing try/commit, and its docstring is updated.
- `db/repositories/budgets.py`: `all_budgets(session)`, `upsert`, `delete_for_category`
  (SQLAlchemy `select`/`delete`; no loading of transactions).
- `services/reports.py`: `CategorySpend` gains `budget: BudgetLine | None = None`;
  `MonthlyDashboard` gains `budgets: list[BudgetLine]` (all budgeted categories incl. those with no
  spend that month) and properties `over_budget` (lines with `is_over`) and `on_track_count`.
  `monthly_dashboard` builds `spend = {category_id: cell.spend}` from the month's totals it already
  has and calls `budgets.budget_lines` once (one extra query). `_empty_dashboard` gets `[]`.
- `services/insights.py`: `InsightsReport` gains `budgets: list[BudgetLine]` and
  `suggestions: list[BudgetSuggestion] | None`; `insights_for_month(session, month, *,
  suggest=False)`; budget lines are computed from the month's `spend_by_month_and_category` (the
  same figures as the dashboard) regardless of `enough_history`; replace the
  `# The budgets rules (T023) are added here.` comment. No budget recommendation is added to the
  ranked list (see Decisions). `_empty_report` gets `budgets=[]`, `suggestions=None`.

### CLI

None.

## Approach

Add one table and one small domain module, then thread a `BudgetLine` list through the two existing
read services so the dashboard and Insights render from identical numbers. All arithmetic is integer
(`divide_rounded` already exists). The suggestion flow is deliberately a plain GET page state plus
one bulk POST so it works without JavaScript and needs no draft storage ("nothing is saved until
Save"). The inline save is the only HTMX piece: a per-row form with `hx-trigger="change"`, replying
with the same cell partial (the `_<thing>.html` convention). Files touched:

- new: `db/migrations/versions/0009_create_budget.py`, `db/repositories/budgets.py`,
  `domain/budgets.py`, `services/budgets.py`, `web/routes/budgets.py`,
  `templates/categories/_budget_cell.html`, `templates/insights/_budgets.html`
- changed: `db/models.py`, `domain/errors.py`, `domain/insights.py` (docstring: budgets card is not a
  ranked rule), `services/categories.py`, `services/reports.py`, `services/insights.py`,
  `web/routes/categories.py` (pass `currency`; budget error re-render), `web/routes/insights.py`
  (`suggest`, errors), `app.py` (include router), `templates/categories/index.html`,
  `templates/insights/index.html`, `templates/dashboard/index.html`,
  `templates/macros/stat_card.html` (add `budget_stat`, remove `count_stat`), `static/js/app.js`
  (`beforeSwap` for budget errors; `data-percent` already handled), `tests/support/site.py`
  (`set_budget`, `suggest_budgets`), the acceptance test file (decorators), `tests/support/builders.py`
  only if the design dataset needs budgets for the screens run (see Slices 7).
- The `layers` import-linter contract holds: routes call services only; services call repositories
  and domain; domain has no I/O.

## Slices

1. **Domain**: `domain/budgets.py` (`BudgetStatus`, `suggest_budget_minor`, `amount_text`) and the two
   error classes, with unit tests (`tests/unit/test_budgets_domain.py`).
2. **Storage**: `Budget` model, migration `0009`, `db/repositories/budgets.py`,
   `_remove_budgets` implemented; migration test updated by the existing comparison; unit tests for
   delete-removes-budget and rename-keeps-it in `tests/unit/test_categories_service.py`.
3. **Budgets service**: `set_budget`, `save_budgets`, `suggest_budgets`, `budget_lines`,
   `budget_amounts` plus `CategoryRow.budget_minor`; `tests/unit/test_budgets_service.py`.
4. **Categories page**: `_budget_cell.html`, `POST /budgets/{category_id}`, `beforeSwap` hook,
   header text; update the `Budget`-absent assertion in `test_categories_routes.py`; route tests.
5. **Dashboard**: `reports.py` budget fields, `budget_stat` macro, Budget column, over-budget row
   styling, transaction count moved to the Transactions card head; update the existing dashboard
   tests for the card's move (and replace `test_the_budgets_card_is_not_part_of_this_milestone_yet`
   with real Budgets assertions); say so in the build notes.
6. **Insights**: `InsightsReport.budgets`/`suggestions`, `_budgets.html`, grid restructure,
   suggest mode, `POST /budgets` bulk save, route tests.
7. **Driver and acceptance**: implement `Site.set_budget` and `Site.suggest_budgets`; delete the two
   skip decorators; run `factory/validate test`. If the `dashboard.png`/`insights.png`/
   `categories.png` screens tests seed data, add the mockup's budgets (Groceries $900, Eating Out &
   Takeaway $400, Shopping $450) to `seed_design_dataset` only if those screens currently skip for
   this reason; otherwise leave them.
8. **Browser test**, phone-width checks, then `factory/validate all` (lint, typecheck, build, test,
   screens) and compare `factory/screens/*.png` with the mockups.

## Test Plan

Unit (`tests/unit/`, `db_session` fixture, shared fakes):

- `test_budgets_domain.py` (parametrized): suggestion rounding 625 -> 630, 624 -> 620, a total of
  $700*3 -> `63000`, exact half cases (`$625` average-after-cut halves round up), 5 -> `None`
  (rounds to 0, documented), zero and negative totals -> `None`, JPY (same minor arithmetic, 1000 =
  ¥10); `BudgetStatus` at equal (not over, percent 100, left 0), one minor unit over (over 1), well
  under (percent capped at 99), zero and negative spend (percent 0, not over); `amount_text`.
- `test_budgets_service.py`: set / change / clear; blank clears when none exists (no error);
  invalid (`0`, `abc`, `-5`, `$5`, three decimals, above max) leaves the row unchanged with the
  exact messages; unknown category; `save_budgets` skips blanks, is all-or-nothing on error;
  `suggest_budgets` window is the 3 calendar months ending with the selected month, divisor 3 even
  with one month of data, refunds net, repayments ignored, a negative category total gets no
  suggestion, existing budget reported as current; `budget_lines` over/left/percent and ordering.
- `test_categories_service.py`: deleting a category removes its budget (and moves transactions),
  renaming keeps the budget.
- `test_reports_service.py`: dashboard `budgets`, `over_budget`, `on_track_count`, a budgeted
  category with no spend that month counted on track; a negative month total with a budget is on
  track.
- `test_insights_service.py`: report carries budgets without `enough_history`; suggest flag.

Integration (`tests/integration/`, `client`/`Site`):

- `test_budgets_routes.py` (new): set, change, clear via plain post (303) and via HTMX (fragment,
  `HX-Request`); 400 with hint text for bad input and typed value preserved; 404 unknown category;
  both routes redirect to `/login` when logged out and 403 without CSRF; bulk save success,
  blank skip, invalid row refuses everything; `next` outside the site falls back to the page.
- `test_categories_routes.py`: budget input per row incl. Other; currency prefix; "Monthly budget is
  optional" text; the old "Budget absent" assertion updated.
- `test_dashboard_routes.py`: Budgets stat in the three states (`No budgets set` with link,
  `On track`, `1 over budget`), Budget column text (`of $900`, `$80 over budget`, `—`), amber row
  marker, count card relocated (text `including 1 repayment` still present, now in the Transactions
  card), one assertion that "Budgets" now appears.
- `test_insights_routes.py`: Budgets card rows, `data-percent` values (capped 100), over row text,
  empty line, suggest mode rows and `Save budgets`, under-3-months still shows budgets and suggest;
  the dashboard and Insights over-budget sets are equal for a multi-category fixture; budget on a
  category with a negative month total is on track with a 0 bar.
- Query-count/performance tests (`test_dashboard_performance.py`, `test_insights_performance.py`):
  update the expected counts by exactly the one added budget query and note it.
- `test_migrations.py` (existing): upgrade head and model comparison cover `budget`; add a check that
  deleting a category row cascades the budget when foreign keys are enabled.

Acceptance: AT-068 and AT-069 pass with `Site.set_budget` (reads the category id and CSRF token from
`/categories`, posts `POST /budgets/{id}` with `amount`, follows redirects, returns visible text) and
`Site.suggest_budgets` (GET `/insights?month=...&suggest=1`, returns `{category: "$630"}` from each
`budget-suggestion` row's `budget-suggestion-category` and `budget-suggestion-amount`).

Browser (`@pytest.mark.browser`, `tests/integration/test_budgets_browser.py`): on `/categories`,
type `600` into Groceries' budget input, press Tab (blur), expect the saved value without a page
load and no CSP console errors; type `abc`, blur, expect the error hint text. On `/insights`
seeded with spend at 50% and 120% of two budgets, the bar widths (bounding box ratio) are about
50% and 100%, the over row says `over budget`, and no element has a `style` attribute in the
markup (only the DOM-set width). Phone width: inputs and Suggest button are at least 44 px high.

Gates: `factory/validate all`.

## Risks

- **Existing tests assert the old dashboard**: the Transactions stat card and "no Budgets card"
  tests must change; keep edits to location/wording only and record them in the build notes.
- **HTMX 400 swap**: without the `beforeSwap` hook the error hint would not show. The hook is
  scoped to `[data-swap-errors]` so other forms keep their behaviour.
- **Query-count tests** (performance tests) will fail by one query if not updated; budgets must be
  one query per page, never per category.
- **Dashboard table width**: a fourth column on a 7/12 card can crowd long category names; wrap the
  name and keep the budget text `whitespace-nowrap`. Check at 768-1023 px (one column) as well.
- **Foreign keys in SQLite**: cascade depends on `PRAGMA foreign_keys`; `_remove_budgets` deletes
  explicitly so correctness does not rely on it.
- **Currency display of inputs**: money is hundredths for every currency, so a JPY user types `600`
  meaning ¥600 (60000 minor); `amount_text` and the parser stay consistent with the transaction edit
  form.

## Decisions

- Over budget is strictly greater than the budget (`spend > budget`); equal is on track — the PRD
  says "over" and the task asks for the equal and one-unit-over cases to differ.
- Suggestions: total of the 3 calendar months ending with the selected month, divided by 3 even when
  fewer months exist; proposals that round to $0, and totals <= 0, get no row — a $0 budget is
  invalid and a budget suggestion with no spend is noise.
- Rounding is half-up in exact integer arithmetic (`total*90 / (3*100*1000)`), never float — avoids
  drift and matches PRD example $700 -> $630.
- The suggest flow is a page state of Insights (`?suggest=1`) with one bulk POST rather than HTMX or
  JS drafts — nothing is stored until Save and it works without JavaScript.
- Saving suggestions is all-or-nothing and blank rows are skipped rather than cleared — a partial
  save would be confusing and suggestions should never delete an existing budget silently.
- The Budgets card output is not added to the ranked recommendation list — the PRD describes budgets
  as a highlight on Insights and the dashboard, with no saving estimate to rank, and the task scope
  names none; `RuleKind.BUDGETS` stays unused.
- Dashboard Budgets stat shows `N over budget`, `On track` or `No budgets set` (task wording) with a
  first-over-category caption in the style of the mockup's "1 over" card — the task text wins over
  the mockup's shorter wording.
- Dashboard and Insights both say `<amount> over budget` in compact money (PRD wording and AT-068),
  where the dashboard mockup abbreviates to `$86.75 over` — the PRD wins on words.
- HTMX budget errors are 400 and swapped via a scoped `htmx:beforeSwap` hook — keeps the design
  standard's 400 for form errors while still showing the hint inline.
- Other can have a budget, as in the mockup — Other is protected from rename/delete only.
- Under-budget bars are capped at 99% so a full bar always means at or over budget — a bar that
  rounds to 100 when 4 cents under is misleading; over is capped at 100% by the PRD design.
