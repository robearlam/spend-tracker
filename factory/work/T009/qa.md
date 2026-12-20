# QA Review: T009 Categorisation, learned rules and the Categories & Rules page

Task: T009
Run: RUN-2026-12-20-T009-QA
Base commit: 991110dd14beed6ac94c803ec9a3a2c3c308ec9d

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` reproduced: lint, typecheck, build, test (945 passed, 45 skipped, all skips are other tasks' pending tests) and screens (12 passed, 7 skipped as pending) all pass. There are three non-blocking issues, listed below.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-032 to AT-038 enabled by deleting the skip decorator only, and passing | Met | `git diff` of `tests/acceptance/test_f04_categorisation.py` shows only seven `@pytest.mark.skip` lines removed (the six rule tests and the 13-categories test). No assertion, input or docstring changed. The four T011 tests stay pending. All pass in `factory/validate test`. |
| Edit drawer matches `transaction-edit.png`; categories page matches the list parts of `categories.png` | Met | `factory/screens/transaction-edit.png` and `categories.png` read beside the mockups. Drawer: header and close, mono summary card with date, type and amount, category select with colour dot, "Was: Other", accent-soft rule offer with checked box and mono keyword input, note, sticky Cancel / Save. Categories: two cards, 13 categories in order with counts, rules table with search and source select, "Yours" row highlighted, pager and footer. Differences are the not-yet-built items (budgets, add, edit, delete, "Couldn't categorise" chip) and the deliberately unshipped mockup merchants. Neither is a clear mismatch. The phone views are covered by browser tests (full-screen sheet, 44 px targets, no overflow). |
| Unit tests: whole-word match, learned beats starter, longest keyword wins, disabled starter skipped, hand-categorised row not re-categorised | Met | `tests/unit/test_categorisation.py` (whole-word parametrised, learned beats a longer starter, longest wins in each tier, disabled skipped, repayment never categorised). `tests/unit/test_rules_service.py` (`test_a_hand_categorised_transaction_is_not_moved`, `test_a_hand_categorised_row_stays_when_a_rule_for_its_merchant_is_learned_later`, reviewed-in-Other and repayment cases). |
| Learned rules persist across `Site.restart` and apply to the next import | Met | AT-037 passes. Migration `0006` has a model-comparison test. |
| Starter rules file test fails on a `.hygiene-denylist` term; no local merchants | Met | `tests/unit/test_starter_rules.py` and `factory/validate lint` (repo hygiene clean). The file holds well-known global and national brands, which PRD line 173 requires. |
| Routes require login and CSRF | Met | Integration tests in `test_categories_routes.py` and `test_transaction_edit_routes.py` cover the 303 to `/login` and the CSRF 403. Code review shows no route exempted. `_safe_next` rejects `//`, backslashes and non-printable characters, so the redirect target cannot leave the site or inject a header. |
| `factory/validate all` passes | Met | Reproduced, 5/5. |

Plan conformance: the design, API contract, data model (revision `0006`, `(kind, value)` unique, FK actions), services and slices all match the plan. The only workflow-adjacent change is a `.gitignore` negation so `domain/data/starter_rules.toml` is tracked. It is needed by the task, and `.github/workflows/` is untouched. Contract check for earlier increments: the only earlier test with changed assertions is `test_the_edit_affordance_is_inert_for_now`, replaced by `test_each_editable_row_links_to_its_edit_drawer`. That test asserted the old disabled pencil, which this task supersedes, so it is not a weakened active test. `test_the_page_window_elides_gaps` only changed the module it calls (`paging.window`), with the same cases and expectations.

## Correctness Pass Findings

1. `db/repositories/transactions.py:221` (really `recategorise`, lines 144-177): **Confirmed, edge case, non-blocking.** `recategorise` selects rows by merchant equality or description ILIKE, and applies none of the categoriser's precedence. With learned rule `UBER EATS` -> Eating Out, teaching `UBER` -> Transport from an `UBER TRIP` row also moves the unreviewed `UBER EATS` rows to Transport (`categorised_by = learned`). The next import would put those rows back in Eating Out, because the longest keyword wins. This follows the literal text of plan decision 5 and the task scope, which don't mention precedence. Overlapping learned keywords are outside normal use, so it doesn't break an acceptance criterion. It is recorded as Issue 1.
2. `db/repositories/transactions.py:231` (ILIKE vs the Python matcher): **Rejected as a normal-use defect, kept as a Low note.** The scenario needs a stored description with a double space. `statement_reader/reader.py:24` collapses whitespace on every line before a transaction exists, so statement-derived descriptions can't contain repeated spaces. The plan's Risks section recorded this. The residual difference is that SQLite `lower()` only folds ASCII, whereas the Python matcher upper-cases Unicode. This is Issue 2.
3. `services/rules.py` `learn_rule`, empty or over-255 merchant: **Rejected, with a nit kept.** An empty merchant can't happen: `normalise_merchant` returns the cleaned description whenever the name would be empty, so it is never empty for a non-empty description. There is no unique-constraint collision either. Merchant and keyword are truncated to 255 characters the same way before `rule_store.find`, so a repeat lookup hits the same row and updates it. An over-long keyword becomes a shorter, broader rule rather than a dead one. `matches_learned` already returns False for an empty value. Noted under Issue 3.
4. `web/routes/transactions.py` ~1942, `selected=view.category_id` on `UnknownCategoryError`: **Confirmed, Low, non-blocking.** The re-rendered form shows the saved category, not the rejected one. The error is only reachable by a hand-built POST (the select offers valid ids only), so a real user never sees it. Issue 3.
5. `web/routes/transactions.py` ~1846, `_safe_next` prefix check: **Confirmed, Low, non-blocking.** `/transactionsfoo` and `/transactions/9999/edit` pass the prefix test. The result is always a same-origin path (`//`, backslash and non-printable characters are refused), so it is not an open redirect and not a header injection. The worst case is a self-inflicted redirect to another page on the same site. Issue 3.
6. `services/rules.py` ~1273, renaming a default category makes starter rules inactive: **Spec question, non-blocking.** The plan (Risks, Decision 2) and build record defer the `starter_rule_setting.category_id` override to T011, which owns rename and delete (its scope says rules follow a rename and names starter-rule overrides on delete). T009 has no rename UI, so nothing in this task can trigger it. Resolution logged with `factory-state decision add`.

The carry-forward note about real brand names in `starter_rules.toml` is acknowledged: PRD line 173 requires it, repo hygiene is clean, and it is not a violation.

## Issues

No blocking issues.

1. **Medium, non-blocking: re-categorisation ignores rule precedence** (`src/spend_tracker/db/repositories/transactions.py:144-177`, `src/spend_tracker/services/rules.py:180-196`). A newly taught short keyword that is a substring of a longer learned or starter rule's text moves rows the longer rule owns, and a later import disagrees. It does not block because overlapping learned rules are outside normal use, it matches the literal scope and plan Decision 5, and no acceptance test is affected.
2. **Low, non-blocking: ILIKE is not the Python matcher** (same function). Collapsing is already guaranteed at read time. The only difference is non-ASCII case folding. It does not block because it is an edge case outside normal use.
3. **Low, non-blocking, three nits:**
   - `learn_rule` silently truncates a keyword longer than 255 characters (broader rule, not a dead one). The input has no `maxlength`.
   - An unknown-category error re-renders with the saved category selected instead of the rejected one, and only a hand-built POST can reach it.
   - `_safe_next` accepts any value starting with `/transactions` (for example `/transactionsfoo`). It is same-origin, so it is neither an open redirect nor header injection.

   None blocks: all are cleanups or edge cases outside normal use.

**Follow-ups (one candidate task):** "Align re-categorisation with the categoriser". Make `recategorise_matching` skip rows that a longer-keyword learned or starter rule would claim, for example by running each candidate row through `Categoriser.assign` and moving only rows where the new rule wins, which also removes the ILIKE versus Python difference. Add `maxlength=255` to the keyword input. Make `_safe_next` require `/transactions` followed by end, `?` or `/`, then keep the rejected category selected on error. This could be folded into T011 or T012, which reuse `recategorise_matching`.

## Test Coverage Review

- Each criterion has a test that would fail without the change. The categoriser is covered by parametrised unit tests for every rule in plan criterion 2. Persistence and import categorisation are covered by AT-033, AT-036 and AT-037 and by `test_imports_service.py` (preview prediction, confirm, a rule learned between preview and confirm). `save_edit` has unit tests (rule created, kind, unchanged category, just this once, re-teach, unknown category, repayment). The drawer and page have route tests (fragment vs full page, 303 vs `HX-Redirect`, `next` allow-list, 400 and 404, unauthenticated 303, CSRF 403) and Playwright tests (open, offer toggling, Esc and focus return, save moves siblings, phone sheet).
- The hand-categorised and reviewed-row rules have service-level tests. There is no test for overlapping learned keywords (Issue 1), which fits it being unimplemented behaviour.
- No new or changed acceptance test defines its own subclass or stand-in of an internal interface; the acceptance diff is the seven decorator deletions only, and they use the shared `Site` driver and `Builders`. The browser tests could not be separately confirmed as executed in this run: the full run reported no browser skips, but I did not inspect the per-test output. The screens run (which needs a browser) did execute and passed.
- Checks not run: none.
