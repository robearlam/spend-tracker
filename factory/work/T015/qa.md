# QA Review — T015: Correct rule, merchant and search matching

Task: T015
Run: RUN-2026-12-21-T015-QA
Base commit: 977f038194e50813dba41deda22565005a8f315b

## Verdict

Pass With Minor Issues

No blocking issues. I reran `factory/validate all` and it passed 5/5: lint (4 contracts kept), mypy strict on 188 files, build, tests (1420 passed, 31 skipped, all pending F7/F10 acceptance tests) and screens (14 passed, 5 skipped). `git diff --stat` shows no change under `tests/acceptance/`. I did not read `.github/` (the guard blocks it from the shell), but the build record says there was no CI change, and the diff stat lists no `.github` file.

## Acceptance Criteria Review

| # | Criterion | Evidence | Result |
|---|---|---|---|
| 1 | Re-categorisation follows the categoriser | `services/rules.py::_winning_ids` runs `load_categoriser(...).with_rule(spec).assign(...)` over the SQL candidates and keeps only rows whose `rule_ref` is the rule's own. The guards (excluded id, repayment, user-categorised, reviewed rows moving only from Other) stay in `recategorise_candidates`. Precedence tests in `tests/unit/test_rules_service.py`. | Met |
| 2 | Preview equals move | `preview_rule_edit` and `recategorise_matching` both call `_winning_ids`. A test compares the preview count with the `save_rule_edit` result for a rule that loses rows. | Met |
| 3 | Same result from every caller | `save_edit` (T009), `save_rule_edit` (T011) and the rename flow (T012) all reach `recategorise_matching`. Tests in `test_transaction_details_service.py` and `test_rules_service.py`. | Met |
| 4 | Unicode-safe merchant matching | `st_key` is registered in `db/engine.py` and used by `count_transactions`, `rename_transactions` and `repoint_aliases`. The unit test renames `Café Étoile` twice with "all". | Met |
| 5 | Alias chains | `apply_alias` follows the chain with a visited set. `repoint_aliases` is now Unicode-safe. Tests for the chain, the cycle and the double rename. | Met |
| 6 | Search folds non-ASCII case | `_contains` uses `instr(st_key(col), normalise_text(term))`. `%` and `_` are literal because there is no LIKE. The 20,000-row performance test passed in the full run. | Met |
| 7 | Keyword length | `RuleValueTooLongError`, `check_keyword_length` called from `learn_rule`, `_edited` and `save_edit` (before any change), and `maxlength="255"` on both inputs. Unit and integration tests. | Met |
| 8 | Rejected category stays selected | The rule route now passes `selected=chosen`. The transaction route shows the submitted id, or `0` for an id that no longer exists. The `category_select` macro renders the empty disabled "Choose a category" option. Integration tests. | Met |
| 9 | `next` same-site only | `web/redirects.py::same_site_path` is used by both `safe_next` helpers. Checked in the code: it refuses `//`, backslash, non-printable characters, a scheme or netloc, and `..` segments. It accepts the exact path, `path/` and `path?`. Table-driven `tests/unit/test_redirects.py`. | Met |
| 10 | Category edit colour | A non-numeric `colour_index` returns 400 with `InvalidColourError` and re-renders. An empty value keeps the current colour. Integration tests. | Met |
| 11 | Starter toggle | Any `enabled` other than `true` or `false` raises `HTTPException(400)` before the service call. Test in the build record. | Met |
| 12 | Rule form disables submit | `hx-disabled-elt="find button[type=submit]"` is on the HTMX form. This deliberately differs from the task text's `this`: `this` would disable the form element, not its buttons, and the two existing drawer forms use the same value. The criterion (buttons disabled while the request runs) is met. | Met |
| 13 | Other-protected over HTMX | The `other_protected` helper returns the `categories/_error.html` fragment with status 400 for HTMX, and the full page for a plain request. It is used at all five call sites. | Met |
| 14 | No acceptance edit, validate passes | Confirmed by `git diff --stat -- tests/acceptance` (empty) and the rerun of `factory/validate all`. | Met |

No mockup is named by the task, so I did not run the screens comparison beyond the passing `factory/validate screens`.

## Correctness Pass Findings

1. **Whitespace-only search yields no filter** (`db/repositories/transactions.py:59`). Confirmed. A search of `" "` used to match descriptions containing a space and now matches everything. It is an edge case outside normal use: the search box has no meaningful whitespace-only query, and the whitespace-only search matched nearly every row before as well. Low, non-blocking.
2. **`learn_rule` truncates the merchant key to 255 characters** (`services/rules.py:323`). Confirmed in the narrow sense that a merchant key over 255 characters would yield a rule that never equals the full key. This is not new: the old code truncated both values the same way. The task removed the truncation for keywords only, and the plan decision 4 says a merchant name is still cut to the column width. It only happens for a merchant name over 255 characters, which a statement line does not normally produce. Low, non-blocking, and a candidate for the follow-up.
3. **Placeholder disables the category on the next save** (`web/routes/transactions.py:254`). Rejected as a defect. A missing `category_id` reaches `save_edit` as `0`, which raises `UnknownCategoryError` (400, `Choose a category`). The re-render then has `chosen is None`, so it shows the saved category selected. Nothing is silently kept or saved, and the user is prompted to choose. The empty option only appears for a well-formed id that no longer exists, where the user has to pick a category anyway. Behaviour matches plan decision 9.
4. **`st_key` is a per-row Python callback with no index** (`db/engine.py:24`). This is the plan's listed risk, and the plan chose it over a stored column (decision 1), so it is a recorded decision and not a defect. The 20,000-row performance test passed. Non-blocking. I did not add a decision-log entry: no existing decision is contradicted, and the choice is already logged.

## Issues

All non-blocking:

1. **Low.** Whitespace-only search is ignored (correctness finding 1). Does not block: edge case, no acceptance criterion depends on it.
2. **Low.** A merchant key over 255 characters still gets a rule that never matches (correctness finding 2). Does not block: pre-existing behaviour, outside normal use, and plan decision 4 keeps it deliberately.
3. **Low.** No search timing check was added to the performance test, so the cost of `st_key` on search and rename is not measured. Does not block: the plan allowed leaving it out, and the dashboard path does not use `st_key`.

Spec note: using `hx-disabled-elt="find button[type=submit]"` instead of the task's `this` is a recorded plan decision (decision 6), not a defect.

Candidate follow-up task (one): "Tidy edge cases of the shared key function": treat a whitespace-only search as a literal match or show that the search was ignored, stop truncating (or refuse) merchant keys over 255 characters in `learn_rule`, and add a search timing check at 20,000 rows to `test_dashboard_performance.py`.

## Test Coverage Review

- Each criterion has a test that would fail without the change: precedence, preview-equals-move and Unicode cases in `tests/unit/test_rules_service.py`; double rename-all, alias chain and long keyword in `tests/unit/test_transaction_details_service.py`; non-ASCII search in `tests/unit/test_transactions_service.py`; chain, cycle and self-alias in `tests/unit/test_merchant.py`; `tests/unit/test_redirects.py`; and the route cases (colour, starter toggle, Other-protected over HTMX, `maxlength`, rejected category) in `tests/integration/test_categories_manage_routes.py` and `tests/integration/test_transaction_edit_routes.py`.
- New tests use the shared fixtures and real services. I found no new subclass or stand-in of an internal interface.
- Existing re-categorise tests were left unchanged and still pass, which covers the sentinel-id path for unsaved rules.
- No acceptance test file was touched, so there is no weakened or removed assertion in an active acceptance test.
- Not run: no check was left unrun. The browser and Docker markers are outside this task.
