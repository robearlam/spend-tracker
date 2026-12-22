# T036 — Undo puts a whole reviewed group back
Epic: E11
Milestone: M4
Depends on: T035
Size: M
Priority: 380
Acceptance tests: AT-089

## Summary

The group "Marked reviewed" toast has an Undo that returns every transaction of the group to the review list, including those that were flagged only as `couldn't categorise` and have since been given a category. Categories, notes and rules stay.

Design: factory/design/screens/review.png
Design: factory/design/screens/review-phone.png

## Scope

In scope (ADR-009):
- Before a group save applies a category (and before any sweep), change its members' `uncategorised` flags to `uncategorised_kept`. The sweep matches only `uncategorised`, so these rows survive this save and later ones. No migration.
- `uncategorised_kept` is worded and drawn as `uncategorised` and is left out of the import summary and its flagged total.
- `POST /review/group/undo` (field `transaction_ids`, ids joined with `.`), declared before `/review/{transaction_id}`: clears `reviewed` on exactly those ids, one commit, then sends the browser to `/review` as the single-card Undo does.
- The Undo form on the group toast.

Out of scope: reverting categories, notes or rules; changing the single-card save or Undo.

## Acceptance Criteria

- [ ] AT-089 is enabled (skip decorator deleted only) and passes; AT-054 to AT-060 and AT-082 to AT-088 pass unedited.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width; the group toast looks and fades like the single-card toast.
- [ ] After a group Undo, a later categorising save (another card, or the edit drawer) does not remove the group's transactions from the list.
- [ ] A transaction categorised and reviewed from a single card still has its `couldn't categorise` flag cleared, as today.
- [ ] Deleting an import or a transaction still removes its kept flags; the import-done page does not count them.
- [ ] Integration tests cover the undo route (success, logged out, missing CSRF 403, unknown or unreviewed ids 404) and one browser test presses Undo on the group toast with no CSP console errors.
- [ ] `factory/validate all` passes.

## Notes
