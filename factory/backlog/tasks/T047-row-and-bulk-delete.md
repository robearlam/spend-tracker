# T047 — Delete from a row, and delete many at once
Epic: E16
Milestone: M7
Depends on: T044, T046
Size: M
Priority: 60
Acceptance tests: AT-146, AT-147, AT-148, AT-152, AT-155

## Summary

Each Transactions row can be deleted without opening it, and a selection can be deleted after one confirmation (PRD 005 New Features 3 and 4, ADR-013).

## Scope

In scope: the row delete button; **Delete** in the bulk bar; `POST /transactions/bulk-delete/ask` and `POST /transactions/bulk-delete`; reuse of `delete_visible` and the selection rules; `CHANGELOG.md`.

Out of scope: Undo; hiding in bulk; changes to the edit drawer and the existing delete route.

## Acceptance Criteria

- Each row and phone card has a delete button next to edit (test id `row-delete`): a link to `/transactions/{id}/delete?next=<current address>` with `data-dialog-open`. At least 44 x 44 px on phones and above the card's tap area without overlapping the edit target.
- It opens the existing question (description, date, amount, **Cancel**, **Delete**). Cancel changes nothing. After deleting the user is on the same timeframe, filters and page, or the new last page.
- The bulk bar has **Delete**. The question (dialog with JavaScript, page without) reads `Delete N transactions? This can't be undone. Importing their statements again brings them back.`, with a **Cancel** link to `next` and a **Delete** form posting the selection as hidden inputs to `/transactions/bulk-delete`. Asking changes nothing.
- Deletion covers repayments, is one commit, and changes nothing if the selection is stale or the matching count differs from `total`, so it never covers more or other rows than the question counted. It never touches hidden transactions.
- Afterwards the user is on the same timeframe and filters (the new last page if needed), nothing selected, with a message giving the number deleted.
- Both new routes need CSRF and login, and work as plain forms.
- AT-146 to AT-148, AT-152 and AT-155 are enabled and pass; AT-045 to AT-050 pass unedited.

## Notes

The driver's `ask_row_delete`, `bulk_ask_delete` and `confirm_delete` read this contract.
