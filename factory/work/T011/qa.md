# QA Review — T011: Manage categories and rules

Task: T011
Run: RUN-2026-12-21-T011-QA
Base commit: 1620649cd6e75be405e422fee09cd3b5911acc39

## Verdict

Pass With Minor Issues

All acceptance criteria are met and `factory/validate all` passes when I re-ran it (lint, mypy strict, build, 1209 tests passed, screens 14 passed). The browser tests also ran and passed (8 passed, none skipped). The issues below are non-blocking.

## Acceptance Criteria Review

- AT-039 to AT-043 are active. The diff of `tests/acceptance/test_f04_categorisation.py` shows only the five `@pytest.mark.skip` decorators removed, plus the now-unused `import pytest` and the two pending constants. No assertion, input or docstring changed. All five pass.
- Criterion 1 (add): the name is trimmed and checked for length (`Category name must be 1 to 40 characters`) and for case-insensitive uniqueness (stored name in the message). A refusal returns 400 and shows the page, and an omitted colour falls back to the pre-chosen one. It is covered by `tests/unit/test_categories_service.py`, `tests/unit/test_category_names.py`, `tests/integration/test_categories_manage_routes.py` and AT-039/040.
- Criterion 2 (rename and recolour): starter rules are pinned by id before the rename. Covered by unit tests and AT-041.
- Criterion 3 (Other): the controls are `<button disabled>` with the reason text visible. The server refuses edit, delete and move for Other with 400 (`routes/categories.py`). It is covered by AT-043 and the integration tests.
- Criterion 4 (delete): delete moves transactions, learned rules and starter rules in one commit with a rollback on `SQLAlchemyError`. The `_remove_budgets` hook is a documented no-op. An unknown or self target is refused with 400 and `Choose a category`. The unit tests cover the single commit, the rollback and re-creation of a deleted name. AT-042 passes.
- Criterion 5 (reorder): the drag-and-drop browser test passes and the order persists after reload. Move up/down forms are present. `/categories/reorder` is declared before the `{category_id:int}` routes.
- Criterion 6 (learned rules): the edit is two-step and nothing is saved before step 2. N comes from the shared conditions builder (`count_recategorisable`), and there is a test that N equals the number moved. The Yes, No, unchanged, collision and empty-keyword cases are covered. Delete uses a confirm dialog.
- Criterion 7 (starter toggle): the Turn off / Turn on button posts to `/categories/rules/starter/{key}/enabled`. It is covered in the integration and unit tests.
- Criterion 8 (page): I compared `factory/screens/categories.png` with `factory/design/screens/categories.png`. The layout, hierarchy, icons, the Other reason line, the add field with the palette, and the highlighted newest rule all match. The differences are the budget inputs (M2), the mockup's "Add rule" button (out of scope per plan decision 10), the extra Move up/down controls (plan) and the "Merchant or keyword" header (design standard). I did not render the phone layout myself. The build record says it was checked, and a browser test asserts no horizontal scroll and 44 px targets at 390 px width.
- Criterion 9 (browser tests): the dialog opens, Esc closes it, focus returns, there are no CSP or console errors, and the reorder persists. All 8 browser tests ran and passed.
- Criterion 10 (integration and unit tests): present, as listed above. `test_auth_gate.py` is covered under Issues item 6.
- Criterion 11: `factory/validate all` passes.

No `.github/workflows/` change. No schema change and no Alembic revision, as planned. The only changes to `tests/` besides new files and the acceptance decorators are `test_auth_gate.py`, `test_categories_routes.py` and `tests/support/site.py`. None is an active acceptance test, and none defines its own stand-in of an internal interface.

## Correctness Pass Findings

1. `web/routes/categories.py`, `edit_page`, `edit_save`, `delete_page`, `delete_save` and `move` on Other: confirmed, but only through a stale or crafted request. `base.html` sets htmx `responseHandling` to swap 400 responses, so a full page from `render_page(...)` would be swapped into `#drawer` or `#dialog` as a nested page. The UI renders Other's edit and delete controls as `disabled` buttons, so normal use never sends them. Recorded as issue 1, Low, non-blocking.
2. `edit_save` with a non-numeric `colour_index`: confirmed. It silently keeps the current colour, while add shows `Choose a colour`. It needs a hand-crafted post, since the form only offers radio swatches. Recorded as issue 2, Low, non-blocking.
3. `rules.py` `starter_enabled`: confirmed. `enabled == "true"` means a missing or other value turns the rule off. The button always posts `true` or `false`, so only a crafted post is affected. It fails safe, because the rule is only turned off. Recorded as issue 3, Low, non-blocking.
4. `_rule_form.html` has no `hx-disabled-elt`: confirmed. `categories/_edit_form.html` and `transactions/_edit_form.html` do have it, and the design standard asks for it. A double click on Yes or No sends the same step-2 post twice. The second post saves the same values and moves 0 rows, so nothing is corrupted. Recorded as issue 4, Low, non-blocking.
5. `safe_next` accepts any path starting with `/categories`: rejected as a defect. The plan specified exactly this rule ("must start with `/categories`, no `//`, printable, no backslash"). It is not an open redirect, because the target is always same-site. A `next` such as `/categories/reorder` would redirect to a route that only accepts POST, but that needs a crafted form. Not an issue. No decision entry is needed, as it follows the plan.

## Issues

All non-blocking.

1. Low. Refusals for Other on the HTMX paths render a full page into the drawer or dialog. It needs a stale or crafted request. Non-blocking: normal use cannot reach it.
2. Low. `edit_save` ignores a malformed colour instead of answering "Choose a colour". Non-blocking: no normal form sends it.
3. Low. The starter toggle treats a missing `enabled` field as off. Non-blocking: crafted input only, and it fails safe.
4. Low. The rule edit form has no `hx-disabled-elt` on its HTMX post, which deviates from the design standard. Non-blocking: a double submit is harmless.
5. Low. `safe_next` accepts `/categoriesXYZ` as well as `/categories/...`. Non-blocking: it is same-site and follows the plan.
6. Low. `tests/support/site.py:category_options()` has a fallback to the delete picker when nothing is imported, because AT-039 calls it first. The fallback is documented in the code, the build record and the decision log. It keeps the acceptance test unchanged, so it is acceptable. `test_auth_gate.py` now fills `{id:int}` parameters with `1`. This is needed because the `:int` convertor makes the walk's literal path not match, and the walk still checks every route. I checked the diff: no assertion was weakened, and both tests still assert 303 to `/login`.

## Test Coverage Review

Each criterion has a test that would fail without the change.

- The five acceptance tests run through the shared `Site` driver, with no inline stand-ins.
- The unit tests cover the name rules, colour choice, add, rename, delete, reorder and the rule service. They include the single-commit check, the rollback and the N-equals-moved check.
- The integration tests cover login redirect and CSRF 403 for the new routes, stale-target delete, Other refusal, hostile `next`, and the Yes and No cases.
- The browser tests cover drag-and-drop, dialog focus and Esc, the drawer question, the phone layout and console errors.
- Gaps: no test for issues 1 to 4, which are crafted-request edge cases. The phone render is covered only by the browser test's assertions, not by a screenshot comparison.

## Follow-ups

Candidate task, "Harden category and rule edge cases":

- Make the Other refusal on HTMX requests return a fragment or an `HX-Reswap`, not a full page.
- Return `Choose a colour` from `edit_save` for a malformed colour, matching add.
- Make the starter toggle reject a missing `enabled` value.
- Add `hx-disabled-elt="find button[type=submit]"` to `_rule_form.html`.
- Tighten `safe_next` to `/categories` followed by `/`, `?` or the end of the string.
