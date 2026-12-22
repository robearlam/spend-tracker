# T042 — Show hidden and Unhide
Epic: E14
Milestone: M6
Depends on: T041
Size: M
Priority: 80
Acceptance tests: AT-124, AT-125, AT-126, AT-127, AT-128

## Summary

The transactions list links to a view of every hidden transaction, each with a one-press **Unhide** (PRD 004, ADR-011).

## Scope

In scope: the **Show hidden** link; `GET /transactions/hidden?page=N`; `POST /transactions/{id}/unhide`; the paged hidden list in `services/hidden.py`; documenting hiding in `README.md` and `CHANGELOG.md`.

Out of scope: editing hidden transactions; filters or search in the hidden view; unhiding several at once; hidden rows on the dashboard's list.

## Acceptance Criteria

- The transactions list always has a link with the text `Show hidden` to `/transactions/hidden`, including its no-data state when everything is hidden and when none are hidden.
- The view lists hidden transactions from every month, newest `(date, id)` first, paged like the list with `rel="next"`, ignoring the list's filters.
- Each row is `data-testid="hidden-row"` with `data-id`, holding `description`, `<time datetime>` in the account's date format, `category` and `amount` (signed as on the list), and an Unhide form (`csrf_token`) posting to `/transactions/{id}/unhide`.
- With none hidden the view says `No hidden transactions`.
- Unhide is one press, works without JavaScript and returns to the hidden view. The transaction counts everywhere again with its category and note, and returns to Review only if it is unreviewed and still has a reason. No checks are re-run.
- Unhiding an unknown or visible id answers 404; missing CSRF is 403; unauthenticated redirects to login.
- The view works at phone width, follows the design standard and has a way back to the list.
- AT-124 to AT-128 are enabled and pass.

## Notes

No mockup shows the view; reuse the transactions list's table and phone cards.
