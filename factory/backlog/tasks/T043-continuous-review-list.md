# T043 — Review is one list that loads as the user scrolls
Epic: E15
Milestone: M7
Depends on: None
Size: L
Priority: 100
Acceptance tests: AT-129, AT-130, AT-131, AT-132

## Summary

The Review page shows the first 50 cards and adds the next 50 as the user nears the end, never skipping or repeating a card, in place of numbered pages (PRD 005, ADR-012, ADR-009 amendment).

## Scope

In scope: the `after` load position; `#review-more` with its `rel="next"` link, loading indicator and failure state; `data-card-key` and dropping repeats in `app.js`; save comparison over every open card; empty state and hidden `reload-note`; removing the range, Previous / Next and `review-pager`; updating the integration tests named by the PRD and the architecture review; `CHANGELOG.md`.

Out of scope: Delete on the cards (T044); continuous loading anywhere else; changes to the card save and hide forms.

## Acceptance Criteria

- The page shows the first 50 cards in today's order; a group is one card and is never split. There is no range, Previous, Next or `review-pager`.
- The last child of the cards' section is `#review-more` (test id `review-more`) holding an ordinary link `rel="next"` to `/review?page=N&after=<date>.<id>`, the only `rel="next"` on the page. It works without JavaScript; `/review?page=N` without `after` (or with an unusable one) means what it did.
- With JavaScript the next load is added automatically near the end of the list, with a loading indicator. A failed load shows `Couldn't load more` and a **Try again** button that works.
- Removing cards (review, hide) before the next load never skips a card; a repeated card (matched by `data-card-key`) is dropped and the one on screen, with its typed text, is kept.
- Saves update every affected card on screen, from any load, without moving the user or losing what was typed. The empty state appears only when nothing is left; the reload note only when no card and no next load remain while the count is above 0. Nothing reloads by itself.
- The `To review` count and badge cover every unreviewed transaction. **Undo** reloads the list from the top.
- A group that loses its newest member and would be sent again, and a learned rule changing cards from several loads, are covered by tests.
- New visible-only queries join the hidden equivalence test (ADR-011). `review_items` and `page_snapshot` only gain optional arguments.
- No CSP console errors; no inline scripts or `style=`; works at phone width, light and dark.
- AT-129 to AT-132 are enabled and pass; AT-054 to AT-060, AT-082 to AT-089 and AT-119 to AT-123 pass unedited.

## Notes

No mockup covers the loading states. The browser tests use the `live_site` fixture in `tests/support/browser.py`.
