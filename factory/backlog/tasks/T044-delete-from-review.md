# T044 — Delete on the Review page's cards
Epic: E15
Milestone: M7
Depends on: T043
Size: M
Priority: 90
Acceptance tests: AT-133, AT-134, AT-135, AT-136, AT-137, AT-138, AT-139

## Summary

A single card, each row of a group and a whole group can be deleted from Review after a confirmation (PRD 005 New Feature 1, ADR-012).

## Scope

In scope: the Delete forms; `POST /review/delete/ask` and `POST /review/delete`; the `delete_visible` repository function; in-place card updates and the toast; `CHANGELOG.md`.

Out of scope: Undo of a delete; deleting from the Transactions page (T047); any change to Mark reviewed or Hide.

## Acceptance Criteria

- A single card has a **Delete** button (test id `review-delete`); a group card has **Delete all** (`review-delete-all`) and a **Delete** (`review-delete`) on each row. Each is its own form, a sibling of the save form, posting `csrf_token`, `transaction_ids` (joined with `.`) and `page` to `/review/delete/ask`.
- The question is a dialog with JavaScript and a page without. For one transaction it is the existing delete question (description, date, amount, "This can't be undone..."); for several, `Delete all N transactions from <merchant>?`. It has a **Cancel** link back to Review and a **Delete** button in a form posting hidden `csrf_token`, `transaction_ids` and `page` to `/review/delete`. Asking and cancelling change nothing.
- Both routes are declared before `/review/{transaction_id}`, need CSRF, and redirect an unauthenticated visitor. Ids no longer open are skipped; none left answers 404.
- After confirming with JavaScript the dialog closes, the card or row leaves in place, a group left with one becomes a single card, counts and badge fall, and the toast reads `Deleted · <description>, <amount>` (group: `Deleted · <merchant>, N transactions, <total>`) with no Undo. Without JavaScript it redirects to the Review page.
- The delete is permanent, its flags go with it, no learned rule or check runs, and re-importing brings the transaction back.
- Deleting before the next load never skips or repeats a card.
- Controls follow the design standard and work at phone width, light and dark, with no CSP console errors.
- AT-133 to AT-139 are enabled and pass; earlier review tests pass unedited.

## Notes

The driver's `review_ask_delete`, `review_ask_delete_all` and `review_confirm_delete` in `tests/support/site.py` read this contract.
