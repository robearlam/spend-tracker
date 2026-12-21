# T017 — Review actions: category, note, reviewed, and the dashboard callout
Epic: E6
Milestone: M2
Depends on: T015, T016
Size: M
Priority: 130
Acceptance tests: AT-057, AT-060

## Summary

For each flagged transaction the user can set the category (and teach the merchant), add a note, and mark it reviewed. Teaching a merchant clears the flags of every transaction it now categorises. The dashboard says how many transactions need review.

Design: `factory/design/screens/review.png` (first card: changed category, rule offer, typed note; toast with Undo), `dashboard.png`

## Scope

In scope:
- **Card actions (HTMX, also plain form posts):** category select with the colour dot; changing it shows the rule offer exactly as the edit drawer does (checked "Always categorise `<MERCHANT>` as **Category**", editable keyword, unchecking = "Just this once"), reusing the T009 service and `recategorise_matching`; a note field; a Reviewed button. Saving a category on a flagged transaction also marks it reviewed.
- **Teaching clears flags:** whenever a transaction's `categorised_by` stops being `none` (user choice, learned rule, a re-categorisation from T009, T011 or T012), its `uncategorised` flag is removed. Do it with one sweep in the service layer after each of those operations, not in the routes. AT-060: teach one of three `EXAMPLE BAKERY` rows and the other two leave the list; a later `SQ *JOES BARBERS` import is not flagged once its rule exists.
- **Reviewed:** sets `reviewed`, removes the card, updates the nav badge through `HX-Trigger`, and shows a toast with Undo (8 s; Undo restores the card and clears `reviewed`). The note shows on the transaction in the Transactions list (the existing `note` testid).
- **Dashboard callout:** `N transactions need review` with a link, above the stat cards in the slot T010 left (`dashboard/index.html`); hidden at 0.
- **Stale tabs** (T013 follow-up): an app-wide `htmx:responseError` handler in `static/js/app.js` shows an error toast ("That item no longer exists. Reload the page.") for a 404 from any HTMX action (review, transactions, import history). No inline script.
- **Driver:** implement `Site.review_update(row, category=, note=, reviewed=, just_this_once=)`.

Out of scope: the other flag checks (T018, T019); re-running checks when a transaction is edited.

## Acceptance Criteria

- [ ] AT-057 and AT-060 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] A browser test covers the rule offer on a card, Reviewed with Undo, and the 404 toast; console and CSP errors fail it.
- [ ] Integration tests: every new route needs login and CSRF; reviewing an unknown or already-reviewed id is a 404 (and a toast over HTMX); "Just this once" creates no rule.
- [ ] Unit tests: the flag sweep after a user edit and after `recategorise_matching`; a flag on a row that is still `none` is left alone.
- [ ] `factory/validate all` passes.

## Notes

- Repayments are never flagged, so the sweep needs no repayment case.
- The review service and the transactions edit service must not each re-implement "set category and maybe learn a rule"; call the T009 function.
