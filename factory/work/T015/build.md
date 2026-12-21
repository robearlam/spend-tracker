# Build Record — T015: Correct rule, merchant and search matching

Task: T015
Run: RUN-2026-12-21-T015-BUILD
Date: 2026-12-21

## Summary

Implemented all seven plan slices.

- **One key function.** `normalise_text` is registered as the deterministic SQLite function `st_key` on every connection (`db/engine.py`). Merchant rename/count/alias re-pointing and the transactions search now compare with it instead of `upper()`/`ILIKE`. `CAFÉ ÉTOILE` renames every time, and `café`/`CAFÉ` search each other.
- **Categoriser-led re-categorisation.** `Assignment.rule_ref`, `Categoriser.with_rule`, and `_winning_ids` in `services/rules.py`. SQL narrows to candidates (`recategorise_candidates`); the categoriser decides which rule owns each; `set_categories` updates in chunks of 500. `recategorise_matching` and `preview_rule_edit` share `_winning_ids`, so the previewed count is the moved count. `save_edit` (T009), `save_rule_edit` (T011) and the rename flow (T012) all go through it.
- **Alias chains.** `apply_alias` follows chains and stops on a cycle. `repoint_aliases` is now Unicode-safe, so A to B then B to C leaves A to C and B to C.
- **Keyword length.** `RULE_VALUE_MAX_LENGTH` (thresholds) and `RuleValueTooLongError` ("Keyword must be 255 characters or fewer"); `check_keyword_length` is called from `learn_rule`, `_edited` and `save_edit`. Nothing is truncated; `maxlength="255"` is on both inputs.
- **Routes and templates.** New `web/redirects.py::same_site_path`, used by both `safe_next` helpers. Non-numeric `colour_index` on category edit returns 400 `Choose a colour`. The starter toggle accepts only `true` or `false`. `_rule_form.html` has `hx-disabled-elt`. New `categories/_error.html` fragment for Other-protected errors over HTMX (400). The category select shows an empty disabled "Choose a category" option when the chosen id matches no category, and both forms show the submitted choice after a rejection.

No schema change, no Alembic revision, no new dependency, no CI change. No file under `tests/acceptance/` was touched.

Deviation from task text (intentional, per plan): `hx-disabled-elt="find button[type=submit]"` rather than `this`, as on the other two drawer forms.

## Files Changed

Source:
- `src/spend_tracker/db/engine.py` (`st_key` registered per connection)
- `src/spend_tracker/db/repositories/merchants.py` (`st_key` comparisons)
- `src/spend_tracker/db/repositories/transactions.py` (search via `st_key`/`instr`; `recategorise_candidates`, `set_categories`; removed `_like_pattern`, `_recategorise_conditions`, `recategorise`, `count_recategorisable`)
- `src/spend_tracker/domain/thresholds.py`, `errors.py`, `merchant.py`
- `src/spend_tracker/services/rules.py`, `services/transactions.py`
- `src/spend_tracker/web/redirects.py` (new)
- `src/spend_tracker/web/routes/categories.py`, `rules.py`, `transactions.py`
- `src/spend_tracker/web/templates/categories/_rule_form.html`, `categories/_error.html` (new), `transactions/_edit_form.html`, `macros/category_select.html`

Tests:
- `tests/unit/test_rules_service.py` (precedence, preview equals move, Unicode, keyword length)
- `tests/unit/test_transaction_details_service.py` (Unicode double rename-all, alias chain, long keyword refusal, longer keyword keeps its rows)
- `tests/unit/test_transactions_service.py` (non-ASCII search)
- `tests/unit/test_merchant.py` (alias chain, cycle, self-alias)
- `tests/unit/test_redirects.py` (new)
- `tests/integration/test_categories_manage_routes.py`, `tests/integration/test_transaction_edit_routes.py`

Other: `factory/decisions.md` (one decision appended through `factory-state`).

## Validation Evidence

Run from the project root after the final change.

| Command | Result |
|---|---|
| `factory/validate all` | PASS (5/5) |
| lint (ruff check, ruff format --check, lint-imports, bandit, repo hygiene) | PASS; 4 contracts kept, 0 broken |
| typecheck (mypy strict) | PASS; 188 source files |
| build | PASS |
| test (`uv run pytest`) | PASS; 1420 passed, 31 skipped (pending acceptance tests for F7 and F10, unrelated to this task) |
| screens | PASS; 14 passed, 5 skipped (F7 insights pending) |

Earlier in the pass the first `factory/validate all` failed lint only (E501 and format on the new tests); fixed with `ruff format` and a re-run. That was one validate-fix round.

The 20,000-row `tests/integration/test_dashboard_performance.py` is untouched and passed within the full run.

`git status` shows no change under `tests/acceptance/`.

## Acceptance Tests Enabled

None. The task lists "None" for PRD acceptance tests; `factory/backlog/acceptance.toml` is unchanged.

## Assumptions and Follow-ups

- Assumption: `save_edit` runs the keyword length check only when the category actually changes, `remember_rule` is on and the type is not a repayment. Otherwise the keyword is unused, and refusing it would block a plain note edit. Logged as a decision.
- Assumption: on a rejected transaction edit, a missing or non-numeric `category_id` still shows the saved category; only a well-formed id that does not exist shows the empty "Choose a category" option. A too-long keyword error is shown under the category select, which is the existing place for the form's error.
- `_edited` and `learn_rule` check the length of the normalised keyword (what is stored), not the raw text. A merchant-kind value is still cut to 255 because it comes from a statement.
- `apply_alias` on a cycle returns the target at which the repeat was detected; callers only need it to terminate.
- Known limit (plan Risk): upper-casing is not full Unicode case folding (NFC vs NFD, Turkish dotless i). Out of scope.
- No search timing check was added to the performance test; the dashboard path does not use `st_key`.

## Standards Additions

- `st_key`: SQLite function name for `normalise_text`, registered in `db/engine.py`. Repositories compare text through `func.st_key(column)`, never `upper()`/`lower()`/`ILIKE`.
- `web/redirects.py::same_site_path(value, section)`: the one validator for `next` fields.
- `RULE_VALUE_MAX_LENGTH` threshold and `RuleValueTooLongError` message "Keyword must be 255 characters or fewer".
- `categories/_error.html`: the HTMX error fragment for a refused change to Other.
