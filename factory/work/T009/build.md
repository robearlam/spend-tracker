# Build Record — T009: Categorisation, learned rules and the Categories & Rules page

Task: T009
Run: RUN-2026-12-20-T009-BUILD
Commit: `T009: Categorisation, learned rules and the Categories & Rules page (RUN-2026-12-20-T009-BUILD)`

## Summary

Implemented all eight plan slices in order.

- **Domain**: `domain/categorisation.py` (pure categoriser: learned beats starter, longest keyword wins, ties go to a merchant rule then lowest id or file order, whole-word starter matching, repayments never categorised, `categorised_by` of `starter`/`learned`/`user`/`none`), `domain/starter_rules.py` (validating TOML loader) and `domain/data/starter_rules.toml` (80 starter rules, global brands and national Australian merchants, no banks, card issuers, local or mockup merchants), `RULES_PAGE_SIZE`, `TransactionNotFoundError`, `UnknownCategoryError` (`Choose a category`).
- **Schema**: models `LearnedRule`, `StarterRuleSetting`; one hand-reviewed Alembic revision `0006` (`learned_rule` unique `(kind, value)`, FK RESTRICT; `starter_rule_setting` keyed by rule key, nullable category override FK SET NULL).
- **Services**: `services/rules.py` (`load_categoriser`, `learn_rule`, `recategorise_matching`, `list_rules`), `services/categories.py`, `services/paging.py` (pagination moved out of `services/transactions.py`, behaviour unchanged), `services/transactions.py` (`get_edit_view`, `save_edit`, `newest_editable_id`), `services/imports.py` (every fresh row is categorised in `_classify`, so the preview shows predicted categories and confirm stores `category_id` and `categorised_by`; `import_category` removed). Repositories: `db/repositories/rules.py`, and `recategorise`, `category_counts`, `get_editable`, `newest_editable_id` in `db/repositories/transactions.py`.
- **Web**: `/categories` page (categories with counts, rules with search, source filter, paging by 10, newest learned rule highlighted); edit drawer at `GET/POST /transactions/{id}/edit` (HTMX fragment or full page, `next` allow-list, 303 or `HX-Redirect`, 400 with `Choose a category`, 404 for a missing id or a repayment); macros `drawer.html` and `category_select.html`; edit links on the transactions list (stretched over the card on phones); `app.js` drawer open/close/Esc/focus return/Tab trap and rule-offer toggling; 200 ms slide in `frontend/app.css` with reduced-motion off switch.
- **Carry-forwards honoured**: (1) the rule offer is a checked "Always categorise ... as **Category**" checkbox (`remember_rule`) with an editable mono keyword input and "Untick for Just this once"; (2) T011 notes below; (3) the suite was re-run after slice 3 (809 non-browser tests green, nothing assumed "everything lands in Other").
- **Tests**: unit tests for the categoriser, starter file, rules service, import categorisation and `save_edit`; migration tests; route tests for the drawer and the page; browser tests (drawer open, offer toggling, save moves siblings, Esc and focus return, close and Cancel, phone sheet, categories on a phone); screens `transaction-edit` and `categories` now DELIVERED. The existing test `test_the_edit_affordance_is_inert_for_now` was replaced (the pencil is now a link, which is this task's intent) and `test_the_page_window_elides_gaps` now calls `paging.window`.

### Assumptions and follow-ups

- Repayments are shown in Other and not counted in the Categories card's counts (decision logged).
- Without JavaScript the rule offer is always visible; the server ignores it while the category is unchanged.
- Hidden `note_included` field distinguishes "clear the note" from "field absent" (FastAPI reads an empty form value as missing). Logged.
- htmx `responseHandling` swaps 400 responses so drawer validation errors render in place. Logged.
- `.gitignore` ignored every `data/` directory, which would have excluded `domain/data/starter_rules.toml` (and broken CI): I added `!src/spend_tracker/domain/data/`. No other CI or workflow change.
- **T011**: renaming or deleting a default category must write a `starter_rule_setting.category_id` override, or the starter rules for it go inactive (`_resolve_starters` resolves by `name_key`). `Site.category_options()` reads the edit drawer of the newest editable transaction (it fails with no transactions), so T011 must repoint it at its Add rule picker for `test_f04_added_category_is_available_everywhere`, which calls it before any import. T011 also owns moving learned rules when a category is deleted (FK is RESTRICT).
- **T012** extends `save_edit` and `Site.edit_transaction` (its date, amount, kind, merchant and rename arguments raise `NotImplementedError` naming T012). `rules.recategorise_matching` is the shared re-categorise step for T011 and T012.
- Learned `keyword` rules re-categorise with SQL `ILIKE` on `original_description`, but match imports on whitespace-collapsed text; the reader already collapses spaces, so no difference is expected.
- The `categories.png` mockup rows (FRESHWAY, METRO FUEL ...) are fictional and deliberately not shipped as starter rules, so the screenshot shows different rules; layout and components match. Budget, add, edit, delete, reorder controls and the "Couldn't categorise" chip are not built (T011, M2).

### Standards Additions

- `data-testid`s: `category-row`, `category-name`, `category-count` (with `data-colour="cat-N"` on the row), `rule-row`, `rule-keyword`, `rule-category`, `rule-source`, `rule-matches`, `range` (rules footer), `edit-description`, `edit-amount`.
- Hooks in `app.js`: `[data-drawer]`, `[data-drawer-open]`, `[data-drawer-close]`, `#drawer`, `[data-edit-form]`, `[data-category-select]` (`data-original-value`, `data-original-name`), `[data-category-dot]`, `[data-category-was]`, `[data-rule-offer]`, `[data-offer-category]`.
- Form fields: `category_id`, `note`, `note_included`, `remember_rule`, `rule_keyword`, `next`.
- Locations: `domain/data/starter_rules.toml`, `.gitignore` negation for it, Alembic revision `0006_create_rules.py`.
- Macros: `macros/drawer.html` (`drawer`), `macros/category_select.html` (`category_select`).
- Learned rule `kind` values `merchant` and `keyword`; `categorised_by` values `starter`, `learned`, `user`, `none`.

## Files Changed

New (source): `src/spend_tracker/domain/categorisation.py`, `domain/starter_rules.py`, `domain/data/starter_rules.toml`, `db/migrations/versions/0006_create_rules.py`, `db/repositories/rules.py`, `services/rules.py`, `services/categories.py`, `services/paging.py`, `web/routes/categories.py`, templates `categories/index.html`, `macros/drawer.html`, `macros/category_select.html`, `transactions/_edit_drawer.html`, `transactions/_edit_form.html`, `transactions/edit.html`.

Modified (source): `app.py`, `db/models.py`, `db/repositories/transactions.py`, `domain/errors.py`, `domain/thresholds.py`, `services/imports.py`, `services/transactions.py`, `web/routes/imports.py`, `web/routes/transactions.py`, `web/static/js/app.js`, templates `base.html`, `imports/_file_section.html`, `transactions/index.html`, `frontend/app.css`, `.gitignore`.

New (tests): `tests/unit/test_categorisation.py`, `test_starter_rules.py`, `test_rules_service.py`, `test_transaction_edit_service.py`, `tests/integration/test_categories_routes.py`, `test_transaction_edit_routes.py`, `test_categorisation_browser.py`.

Modified (tests): `tests/acceptance/test_f04_categorisation.py` (seven skip decorators deleted, nothing else), `tests/integration/test_migrations.py`, `test_transactions_routes.py`, `tests/unit/test_imports_service.py`, `test_transactions_service.py`, `tests/screens/test_screens.py`, `tests/support/site.py` (`categories`, `category_options`, `rules`, `edit_transaction`), `tests/support/html.py` (`textarea_value`), `factory/backlog/acceptance.toml` (AT-032 to AT-038 `enabled = true`).

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate lint` | PASS (ruff, ruff format, lint-imports 4 kept 0 broken, bandit, repo hygiene clean) |
| `factory/validate typecheck` | PASS (mypy strict, 154 source files) |
| `factory/validate build` | PASS (CSS and vendored JS) |
| `factory/validate test` | PASS: 945 passed, 45 skipped (pending acceptance tests of later tasks, T011's five category-management tests among them) |
| `factory/validate screens` | PASS: 12 passed, 7 skipped (pending F5, F6, F7 screens); `factory/screens/transaction-edit.png` and `categories.png` compared with the mockups at 1440 px |
| `factory/validate all` | PASS (5/5), run after one fix round (6 lint findings: line lengths, an en dash, two style rules) |

The drawer at 390 px and the Categories page at 390 px were checked by screenshot during development and by browser tests (full-screen sheet, 44 px close and Save, no horizontal overflow, no console or CSP errors).

## Acceptance Tests Enabled

AT-032, AT-033, AT-034, AT-035, AT-036, AT-037, AT-038 in `tests/acceptance/test_f04_categorisation.py`: the `@pytest.mark.skip` decorator was deleted from each (the six rule tests and `test_f04_fresh_install_lists_the_thirteen_default_categories`) and `enabled = true` set in `factory/backlog/acceptance.toml`. Assertions untouched; all seven pass.
