# T023 — Budgets and suggested budgets
Epic: E7
Milestone: M2
Depends on: T020
Size: M
Priority: 190
Acceptance tests: AT-068, AT-069

## Summary

The user can give each category an optional monthly budget, see over-budget categories highlighted on the Insights page and the dashboard, and press "Suggest budgets" to get a starting point.

Design: `factory/design/screens/categories.png` (inline budget), `insights.png` (Budgets card), `dashboard.png` (Budgets stat, one category over budget)

## Scope

In scope:
- **Storage:** Alembic revision for `budget` (category UNIQUE, ON DELETE CASCADE, `amount_minor` positive). Replace the `_remove_budgets` no-op hook in `services/categories.py` so deleting a category removes its budget in the same unit of work; renaming keeps it.
- **Set a budget:** on the Categories & Rules page, an inline amount per category that saves on blur (HTMX, fragment reply), cleared to remove it. Validate like other amounts (positive, at most the app's maximum, currency decimals); error text in the field hint.
- **Over budget:** the Insights Budgets card shows each budgeted category with an 8 px progress bar (teal under budget, amber over, capped at 100% width) and `$80 over budget` (compact money); over-budget rows get the amber-soft background. The dashboard category table marks the same rows with the same words, and the stat card in the slot T010 left shows `N over budget` or `No budgets set` with a link to Categories & Rules (it replaces the Transactions count card, which moves to the transactions card header).
- **Suggest budgets:** a button on the Budgets card proposes each category's budget as 10% below its 3-month average, rounded to the nearest $10 (in the currency's units). (assumed) The 3 months are the calendar months ending with the selected one, the total divided by 3; categories with no spend get no suggestion; nothing is saved until the user presses Save, and every proposal is editable. Constants in `domain/thresholds.py`.
- **Under 3 months of data** (T020's rule): budgets still work and show.
- **Driver:** implement `Site.set_budget(category, amount)` and `Site.suggest_budgets(month)`; add `data-testid`s `budget-input`, `budget-row`, `budget-over`, `suggest-budgets`, `budget-suggestion`.

Out of scope: dismissing (T024); alerts or notifications; per-month budgets.

## Acceptance Criteria

- [ ] AT-068 and AT-069 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The Categories page, Insights Budgets card and dashboard match their mockups at desktop and phone width.
- [ ] Unit tests: rounding to the nearest $10 (625 to 630, 624 to 620, 5 to 10 or 0 as the code decides and documents), zero and negative averages, JPY, over-budget arithmetic at equal (not over) and one minor unit over.
- [ ] Integration tests: set, change and clear a budget; deleting a category deletes its budget; a budget on a category with a negative month total; every route needs login and CSRF; the dashboard and Insights show the same over-budget set.
- [ ] A browser test covers save on blur and the progress bar widths (set by `app.js` from `data-percent`; no `style=`).
- [ ] `factory/validate all` passes.

## Notes

- Money is integer hundredths throughout; budgets are `*_minor`.
- Existing dashboard tests that assert on the Transactions stat card move with it; update those tests only for the card's location, and say so in the build notes.
