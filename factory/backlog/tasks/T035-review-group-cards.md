# T035 — Group a merchant's review cards into one and review them together
Epic: E11
Milestone: M4
Depends on: None
Size: L
Priority: 370
Acceptance tests: AT-082, AT-083, AT-084, AT-085, AT-086, AT-087, AT-088

## Summary

On `/review`, a merchant with two or more open (flagged, unreviewed) transactions is shown as one group card. Its category picker, note, "Just this once" option and Mark reviewed button act on every transaction in the group. Design: `factory/adr/ADR-009-review-cards-grouped-by-merchant.md` and `factory/prds/002-change.md`.

Design: factory/design/screens/review.png
Design: factory/design/screens/review-phone.png

## Scope

In scope:
- **Listing (ADR-009):** group on read by `merchant_key`; page by card in SQL with a fixed number of queries per page; cards ordered by newest transaction `(date, id)` descending; group rows oldest first. `ReviewPage.total` counts transactions, `pagination.total` counts cards, `unreviewed_count` is unchanged.
- **Group card:** `review/_group.html` with the test ids, element id and form of ADR-009 and design standard section 6. The single card's markup and route stay as they are.
- **Group save:** `POST /review/group`, declared before `/review/{transaction_id}`. Category, `Keep current categories`, note rules, rule offer with editable keyword, one commit, one rule learned, one re-categorisation pass, through a many-transaction step in `services/rules.py` that `set_user_category` shares. CSRF and login as on every state-changing route.
- **Group toast:** "Marked reviewed" naming the merchant, the number of transactions and the total. Undo for groups is T036, so this toast has no Undo yet.
- **In-place updates:** the page snapshot compares cards, not single transactions (ADR-009): a gone card is removed, a changed one re-rendered, a group left with one transaction becomes a single card; the empty and reload states count cards.
- **Test driver:** `Site.review_items` also reads group rows (merchant from the group), and `Site.review_update` submits the group's form for a grouped row (`_group_form` in `tests/support/site.py` finds it). Signatures and return values are unchanged. Without this AT-060 fails.
- **Other tests:** update the integration tests, unit tests and browser tests that expect one card per transaction for one merchant (`test_review_routes.py`, `test_review_browser.py`). Trailing numbers are stripped from merchant names, so `UNKNOWN SHOP 000` to `050` are one merchant.
- **Screens:** add a second `ACME WIDGETS PTY` row to `FLAGGED_PAYMENTS` in `tests/screens/test_screens.py`, so `review` and `review-phone` show a group card beside single cards.

Out of scope: group Undo and keeping flags (T036); grouping anywhere other than Review; splitting a group; changing how merchant names are derived or which transactions are flagged.

## Acceptance Criteria

- [ ] AT-082 to AT-088 are enabled (skip decorator deleted only) and pass; AT-054 to AT-060 pass with their test file unedited.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width; the group card, which has no mockup, looks like the current review card and its rows stack on phones.
- [ ] A save acts only on the submitted ids that are still open; none open answers 404. A transaction flagged after the page was loaded stays in the list.
- [ ] Choosing a category that differs from any member's sets it on every member, including one categorised by hand earlier; a blank choice leaves categories alone.
- [ ] Notes: matching stored notes pre-fill the field and behave as on a single card; differing notes start empty, blank keeps each, typed text replaces all.
- [ ] A refused save (unknown category, keyword too long) re-renders the group card with the message and the typed values, and changes nothing.
- [ ] The group form works as a plain POST without JavaScript; no inline script or `style=` attribute; logs gain no description, amount or merchant name.
- [ ] Integration tests cover the group route (success, logged out, missing CSRF 403), the in-place updates after a single and a group save, and a group of several hundred transactions saving in one request with no per-row query growth.
- [ ] `factory/validate all` passes.

## Notes

- The merchant name of `EXAMPLE BAKERY HILLTON` is the whole description (no processor prefix or number), although the PRD writes `EXAMPLE BAKERY`. Do not change the derivation.
