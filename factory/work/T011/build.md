# Build Record — T011: Manage categories and rules

Task: T011
Run: RUN-2026-12-21-T011-BUILD
Date: 2026-12-21

## Summary

Implemented all nine plan slices.

- Add, rename, recolour, reorder and delete categories. Delete moves transactions (repayments too), learned rules and starter rules to a chosen target in one commit, through a documented no-op `_remove_budgets` hook.
- Starter rules are pinned by id (`StarterRuleSetting.category_id`) on rename and delete, so a later category with the old default name cannot capture them.
- Learned rules can be edited (two-step Yes / No question; N comes from a shared conditions builder) and deleted. Starter rules can be turned off and on.
- Native `<dialog>` confirmations, drag and drop reorder with Move up/down fallback, and Other is protected both in the UI (disabled, with the reason) and on the server (400).
- No schema change and no Alembic revision.
- The existing `test_the_page_header_and_the_unbuilt_controls` was updated (it now asserts the Other reason text).

Deviations and notes:

- `Site.category_options()` falls back to the delete question's picker when nothing is imported (AT-039 calls it first). See the decision log.
- `tests/integration/test_auth_gate.py` now fills `{id:int}` path parameters with `1`.
- Added `CategoryNotFoundError` and `InvalidColourError` (messages "That category doesn't exist" and "Choose a colour"), which the plan did not list.
- A phone render was checked visually (no horizontal overflow, 44 px controls).
- The desktop screen matches the mockup except for the budget inputs, the mockup's "Add rule" button (out of scope), and extra Move up/down buttons.

## Files Changed

- Domain: `domain/thresholds.py`, `domain/categories.py`, `domain/errors.py`.
- Repositories: `db/repositories/transactions.py` (shared conditions builder, `count_recategorisable`, `move_category`), `db/repositories/rules.py`.
- Services: `services/categories.py`, `services/rules.py`.
- Routes: `web/routes/categories.py`, new `web/routes/rules.py`, `app.py`.
- Templates:
  - `categories/index.html`
  - `categories/_edit_form.html`, `_edit_drawer.html`, `edit.html`
  - `categories/_delete_form.html`, `_delete_dialog.html`, `delete.html`
  - `categories/_rule_form.html`, `_rule_drawer.html`, `rule_edit.html`
  - `categories/_rule_delete_form.html`, `_rule_delete_dialog.html`, `rule_delete.html`
  - `macros/confirm_dialog.html`, `macros/palette.html`, `macros/icons.html`
- JS: `web/static/js/app.js` (dialogs, reorder, Esc guard).
- Tests:
  - `tests/unit/test_category_names.py`, `test_categories_service.py`, `test_rules_service.py`
  - `tests/integration/test_categories_manage_routes.py`, `test_categories_browser.py`, `test_categories_routes.py`, `test_auth_gate.py`
  - `tests/support/site.py`
  - `tests/acceptance/test_f04_categorisation.py` (skip decorators only, plus the now-unused `pytest` import and pending constants)
- `factory/backlog/acceptance.toml` (AT-039 to AT-043 enabled).

## Validation Evidence

- `factory/validate all`: PASS (5/5).
  - lint (ruff, format, import-linter 4 kept, bandit, hygiene): pass.
  - typecheck (mypy strict, 170 files): pass.
  - build: pass.
  - test: 1209 passed, 37 skipped (other features' pending tests).
  - screens: 14 passed, 5 skipped (F7 insights pending).
- The first runs failed lint, mypy and the auth-gate test. I fixed all three (2 validate-fix rounds).

## Acceptance Tests Enabled

AT-039 `test_f04_added_category_is_available_everywhere`, AT-040 `test_f04_category_names_are_unique_ignoring_case`, AT-041 `test_f04_renaming_a_category_renames_it_everywhere`, AT-042 `test_f04_deleting_a_category_moves_its_transactions_and_rules`, AT-043 `test_f04_other_cannot_be_deleted_or_renamed`. All pass; `enabled = true` in `factory/backlog/acceptance.toml`.

## Standards Additions

- `data-testid`: `category-edit`, `category-delete`, `category-reason`, `rule-edit`, `rule-delete`, `rule-toggle`, `rule-question`.
- Attributes: `data-category-id`, `data-rule-id`, `data-rule-key`, `data-reorder-list`, `data-reorder-form`, `data-drag-handle`, `data-modal`, `data-dialog-open`, `data-dialog-close`.
- Containers and macros: `#dialog` container, `macros/confirm_dialog.html`, `macros/palette.html`.
- Convention: routes use the `{id:int}` path convertor for numeric ids (404 for non-numeric).

## Assumptions and Follow-ups

- Palette selection of an out-of-range colour is refused (400, "Choose a colour").
- A changed rule keyword always becomes a `keyword` rule, so a clash is only on (kind, value). A keyword rule and a merchant rule with the same text can coexist.
- The M2 budgets task fills `_remove_budgets` and adds the "Its budget is removed." note to the delete dialog.
