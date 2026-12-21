# Build Record — T017: Review actions, flag sweep and dashboard callout

Task: T017
Run: RUN-2026-12-21-T017-BUILD
Commit: 2e47030

## Summary

Each Review card is now a form: category picker with the rule offer, note, and Mark reviewed. Saving removes the card with a "Marked reviewed" toast and Undo, and updates the nav badges and the "To review" count from an `HX-Trigger` header. One flag sweep runs after every write that categorises a transaction, so teaching a merchant clears the "couldn't categorise" flag of every transaction it now owns. The dashboard shows "N transactions need review" above the stat cards. A 404 from any HTMX action shows a "That item no longer exists" toast.

- `rules.set_user_category` is extracted from `save_edit`. The edit drawer and the review card both use it.
- `flags.clear_resolved_uncategorised` is one DELETE. It runs from `recategorise_matching`, `set_user_category`, and the ends of `save_edit` and `revert_edit`. `review.clear_resolved_flags` is the public wrapper.
- `review.update_card`, `undo_reviewed`, `review_card`. `ReviewItem` gains `category_id` and `note`; `ReviewPage` gains `categories`.
- Routes `POST /review/{id}` and `POST /review/{id}/undo`. HTMX gets a fragment plus `HX-Trigger`. Plain posts get a 303. A 400 re-renders the card, or the full page for plain posts.
- Templates: `review/_card.html` (form), `_empty.html`, `_reviewed.html`, `_reviewed_toast.html`, `#review-list` wrapper, `#toasts` in `frame.html`, `category_select` `field_id`, dashboard callout.
- `app.js`: toast fade after 8 s, `review-changed` badge/tab update, `htmx:responseError` 404 toast.

## Files Changed

Source:
- `src/spend_tracker/db/repositories/flags.py`
- `src/spend_tracker/services/rules.py`
- `src/spend_tracker/services/transactions.py`
- `src/spend_tracker/services/review.py`
- `src/spend_tracker/web/routes/review.py`
- `src/spend_tracker/web/static/js/app.js`

Templates (all under `src/spend_tracker/web/templates/`):
- `review/_card.html`
- `review/index.html`
- `review/_empty.html` (new)
- `review/_reviewed.html` (new)
- `review/_reviewed_toast.html` (new)
- `macros/category_select.html`
- `frame.html`
- `dashboard/index.html`

Tests and backlog:
- `tests/support/site.py` (`review_update`)
- `tests/support/html.py` (`form_by_action`)
- `tests/acceptance/test_f05_anomalies.py` (two skip decorators removed)
- `tests/unit/test_review_service.py`
- `tests/unit/test_rules_service.py`
- `tests/unit/test_transaction_edit_service.py`
- `tests/integration/test_review_routes.py`
- `tests/integration/test_review_browser.py` (new)
- `tests/integration/test_dashboard_routes.py`
- `tests/integration/test_settings.py` (one assertion narrowed, see Assumptions)
- `factory/backlog/acceptance.toml`

## Validation Evidence

Validate-fix rounds used: 3 of 3.
- Round 1 failed: ruff line length and SIM102, mypy typing in `flags.py` and a test helper, and 6 `test_settings` failures.
- Round 2 failed: ruff UP044 only.
- Round 3 passed.

Final `factory/validate all`: RESULT PASS (5/5).

| Command | Result |
|---|---|
| `factory/validate lint` (ruff, format, lint-imports, bandit, hygiene) | PASS, 4 import contracts kept |
| `factory/validate typecheck` (mypy strict) | PASS, 196 source files |
| `factory/validate build` | PASS |
| `factory/validate test` | PASS, 1523 passed, 28 skipped (other tasks' pending tests, Docker), 0 failed |
| `factory/validate screens` | PASS, 17 passed, 2 skipped (F7 insights pending) |

New tests: unit for the sweep (`recategorise_matching`, `save_rule_edit`, `set_user_category`, `save_edit`) and the review service. Integration for both routes, the dashboard callout and the page contract. Five browser tests: rule offer and Just this once, Reviewed with Undo and badge, last card and empty state, 8 s toast fade, stale-card 404 toast. Browser tests fail on console errors, so CSP is covered.

I read `factory/screens/review.png` against `factory/design/screens/review.png`. Layout matches: header, reason chip, category and note and button row, hidden rule offer.

## Acceptance Tests Enabled

- AT-057 `test_f05_note_and_reviewed_removes_it_from_the_list`: skip removed, `enabled = true`, passes.
- AT-060 `test_f05_teaching_a_merchant_clears_its_flags`: skip removed, `enabled = true`, passes.

Assertions are untouched. `Site.review_update` is implemented in `tests/support/site.py`.

## Assumptions and Follow-ups

- **Undo does not require a flag.** The plan says Undo 404s unless the transaction is reviewed and flagged. A category change sweeps the card's own flag, so that check would make Undo fail after the action it reverses. Undo therefore needs only `reviewed`, and 404s otherwise. After a category change plus Undo, the category and rule stay and the card is not listed again, because it is no longer uncategorised. Logged as a decision.
- **The `category` test id is a hidden span.** The plan keeps the `category` test id, but the card's static category tag is gone. A `sr-only` `aria-hidden` span carries the saved category name for the page contract that `Site.review_items` reads.
- **Page-end hint.** The server estimates whether the card was the last one on its page from the count before the save and the `page` field. A card swept by a rule stays visible until reload, and acting on it gives the 404 toast.
- **Rule offer without JavaScript.** The offer is always shown, as in the edit drawer. `syncEditForm` hides it until the category changes.
- **Edited existing test.** `test_settings.py::test_other_saved_values_show_no_message` asserted no `role="status"` on the page. The always-present `#toasts` region has that role, so the assertion now targets the alert's `role="status" class=`. The dashboard test that asserted no callout is now a Budgets-only check, with callout tests added.
- **Callout copy.** Follows the plan: "N transactions need review" with a "Review them →" link. The mockup says "Review now"; only the visual layout was followed.
- Not built: the mockup's reason-line extras ("first seen this month", medians), which belong to T018 and T019.

## Standards Additions

- `data-testid`: `review-callout`, `review-callout-text`, `toast`, `toast-detail`, `toast-error`, `mark-reviewed`, `reload-note`.
- Hooks: `data-toast`, `data-toast-undo`, `#toasts` (toast region), `#review-list`, `#review-card-{id}`.
- HX-Trigger event: `review-changed` with `{"count": N}`.
- Element ids on a card: `category-{id}`, `note-{id}`, `review-card-{id}`. The keyword input has no id (it is labelled by `aria-label`), so the plan's `keyword-{id}` was not needed. The `category_select` macro takes an optional `field_id`.
- CI: unchanged.
