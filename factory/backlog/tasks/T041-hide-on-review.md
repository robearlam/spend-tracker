# T041 — Hide, Hide all and Undo on the Review page
Epic: E14
Milestone: M6
Depends on: T040
Size: M
Priority: 90
Acceptance tests: AT-119, AT-120, AT-121, AT-122, AT-123

## Summary

Each review card can be hidden in one press, a group can be hidden whole or row by row, and the toast's **Undo** brings back exactly what was hidden (PRD 004, ADR-009 amendment, ADR-011).

## Scope

In scope: the Hide forms on single and group cards; `POST /review/hide` and `POST /review/hide/undo`; unhide ids in `services/hidden.py`; in-place card updates and the toast; updating `tests/integration/test_review_group_routes.py` where it expects one form per group card.

Out of scope: the hidden view (T042); Undo from the drawer; any change to the save forms, their actions or fields; confirmation questions.

## Acceptance Criteria

- A single card has one Hide form; a group card has a **Hide all** form and one **Hide** form per row. Each posts `csrf_token`, `transaction_ids` (joined with `.`) and `page` to `/review/hide`, and is a sibling of the save form, never inside it.
- Both routes are declared before `/review/{transaction_id}`, need CSRF, and redirect an unauthenticated visitor.
- With JavaScript the card leaves in place, the badge and counts update, a group left with one transaction becomes a single card, and the empty and reload states are right; other cards keep what was typed.
- The toast reads `Hidden · <description>, <amount>`, or for Hide all `Hidden · <merchant>, N transactions, <total>`, with an **Undo** form posting the hidden ids to `/review/hide/undo`; Undo unhides only those and reloads the list.
- Without JavaScript Hide is a plain post that redirects to the same Review page.
- Ids already hidden or unknown are skipped; none left answers 404. A stale group save acts only on members still visible.
- Nothing but `hidden` changes: no category, note, reviewed state, rule or check.
- A browser test covers hiding a group row and Undo, with no CSP console errors. The controls work at phone width and follow the design standard.
- AT-119 to AT-123 are enabled and pass; AT-054 to AT-060 and AT-082 to AT-089 pass unedited.

## Notes

No mockup shows these controls. The driver's `review_hide`, `review_hide_all` and `review_hide_undo` send the HTMX requests and read the Undo form from the response.
