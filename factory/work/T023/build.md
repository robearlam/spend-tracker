# Build Record — T023: Budgets and suggested budgets

Run: RUN-2026-12-21-T023-BUILD
Date: 2026-12-21

## Summary

Implemented the plan's slices in order: pure domain (`domain/budgets.py`), `budget` table
(model, migration `0009`, repository), budgets service, Categories & Rules budget field
(`POST /budgets/{category_id}`, HTMX save on change, plain-form fallback), dashboard (Budgets stat
card, Budget column, over-budget rows, transaction count moved into the Transactions card head),
Insights Budgets card with suggest mode (`?suggest=1`) and the bulk `POST /budgets`, driver methods,
AT-068 and AT-069 turned on, browser test and screens. The dashboard and Insights both read
`services.budgets.budget_lines`, so they list the same over-budget set.

Existing tests changed for this task (location or wording only; no acceptance assertion edited,
only the two skip decorators and the then-unused `PENDING_BUDGETS` constant removed):

- `tests/integration/test_dashboard_routes.py`: `test_the_budgets_card_is_not_part_of_this_milestone_yet`
  replaced by real Budgets tests; the Transactions count test now reads the count from the
  Transactions card (`transaction-count`) because the fourth stat card became Budgets.
- `tests/integration/test_categories_routes.py`: the "Budget absent" assertion removed
  (`"Budget"` is no longer in the absent list); now asserts "Monthly budget is optional".
- `tests/unit/test_charts_data.py`: `MonthlyDashboard(...)` gains the new `budgets=[]` argument.
- `tests/screens/test_screens.py`: seeds the mockups' three budgets (and November spend for the
  Insights screens) so the screens show the budget UI; the plan said to do this only if the
  screens skipped, but it was needed to compare layouts with the mockups.

## Files Changed

New: `src/spend_tracker/domain/budgets.py`, `db/migrations/versions/0009_create_budget.py`,
`db/repositories/budgets.py`, `services/budgets.py`, `web/routes/budgets.py`,
`web/templates/categories/_budget_cell.html`, `web/templates/insights/_budgets.html`,
`tests/unit/test_budgets_domain.py`, `tests/unit/test_budgets_service.py`,
`tests/integration/test_budgets_routes.py`, `tests/integration/test_budgets_browser.py`.

Changed: `app.py`, `db/models.py` (`Budget`), `domain/errors.py` (`BudgetAmountError`,
`InvalidBudgetsError`), `domain/insights.py` (docstring), `services/categories.py` (budget on
`CategoryRow`, `get_category`, `_remove_budgets`), `services/reports.py`, `services/insights.py`,
`web/formatting.py` and `web/templating.py` (`currency_symbol`, `amount_field` filters),
`web/routes/categories.py` (`BudgetEdit`, `currency`), `web/routes/insights.py` (`suggest`,
`render_page`), `web/static/js/app.js` (`htmx:beforeSwap` for `[data-swap-errors]`),
templates `categories/index.html`, `dashboard/index.html`, `insights/index.html`,
`macros/stat_card.html` (`budget_stat` replaces `count_stat`), `factory/backlog/acceptance.toml`,
`tests/support/site.py` (`set_budget`, `suggest_budgets`), `tests/support/html.py`
(`labelled_inputs`), `tests/acceptance/test_f07_insights.py`, `tests/integration/test_migrations.py`,
`tests/unit/test_categories_service.py`, `test_reports_service.py`, `test_insights_service.py`.

Deviations from the plan: the Categories grid is 11fr/12fr (was 5fr/7fr) and each row shows its
count under the name, so the budget field fits beside the row buttons. The form uses
`hx-trigger="change, submit"`. The performance tests are time-budget tests with no query counts,
so there was nothing to update; a unit test asserts `budget_lines` is one query for any number of
budgets. No CI changes.

## Validation Evidence

- `factory/validate all`: PASS (5/5).
  - lint (ruff, format, lint-imports 4 kept, bandit, hygiene): PASS
  - typecheck (mypy strict, 217 files): PASS
  - build: PASS
  - test (`uv run pytest`): PASS, 1945 passed, 13 skipped (pending F10 and Docker, unrelated)
  - screens: PASS, 19 passed. Compared `factory/screens/categories.png`, `insights.png`,
    `insights-phone.png`, `dashboard.png` with the mockups; layout matches (the dashboard shows
    the "On track" state because its seeded November has no over-budget category, over rows are
    covered by tests and the Insights screens).
- Earlier validate rounds failed on lint (line lengths) and two browser tests (clearing a field
  mid-HTMX-settle; the category drag test when rows wrapped); fixed within the 3 rounds.

## Acceptance Tests Enabled

- AT-068 `test_f07_over_budget_category_is_highlighted`: skip decorator removed, `enabled = true`.
- AT-069 `test_f07_suggest_budgets_proposes_ten_percent_below_the_three_month_average`: skip
  decorator removed, `enabled = true`.

Both pass. Assertions untouched.

## Standards Additions

- `data-testid`: `budget-input`, `budget-row`, `budget-name`, `budget-over`, `budget-left`,
  `budgets-summary`, `budgets-empty`, `category-budget`, `transaction-count`, `suggest-budgets`,
  `suggest-form`, `budget-suggestion`, `budget-suggestion-category`, `budget-suggestion-amount`,
  `budget-suggestions-empty`.
- `data-swap-errors` on a form makes `app.js` swap its HTMX 400 answers in.
- Partial `categories/_budget_cell.html`; routes `POST /budgets/{category_id}` and `POST /budgets`.

## Assumptions and Follow-ups

- Spending exactly the budget is on track; suggestions for totals under $16.67 (3 months) get no row.
- Firefox may not allow selecting text inside a budget field of a draggable row; untested.
