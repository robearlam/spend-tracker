# ADR-012: Continuous Review list and delete from Review

Date: 2026-12-24

## Status

Accepted (RUN-2026-12-24-PROJECT-ARCHREV)

## Context

Increment 5 (`factory/prds/005-change.md`) replaces the Review page's pages with one list that loads 50 more cards as the user nears the end, and adds Delete to the cards. Reviewing, hiding or deleting before scrolling on must never skip a later card or show one twice. A plain page offset cannot do that: cards that leave shift later ones into page 1. ADR-009 also compares only the cards of one page after a save, and now cards of several loads are on screen. No stack change or migration is allowed, the CSP forbids inline scripts, and earlier acceptance tests must pass unedited.

## Decision

**Load position is a value, not an offset.** A card's position is the `(date, id)` of its newest open member, the order of ADR-009. The link at the end of a load is `/review?page=N&after=<YYYY-MM-DD>.<id>`, where `after` is the position of the last card loaded. With a usable `after` the page holds the next 50 cards strictly below that position (`open_card_keys(..., before=)`, one row more to know whether there is another load), and `page` is only the label the card forms post back (not clamped). Without `after`, or with one that does not parse, `/review?page=N` means what it did. `review.review_items(session, currency, page)` keeps its signature and gains a keyword-only `after=None`; `ReviewPage` gains the next load's position (None at the end).

Removing transactions only moves a card down, so a card not yet loaded stays below the position and is never skipped. A loaded group that loses its newest member can move below it and be sent again. Every card therefore carries `data-card-key` (the 16 hex of ADR-009's group id, also on single cards), and after a load `app.js` removes any later card whose key is already in the list. The card already on screen, with what the user typed, is the one kept.

**Loading.** `#review-more` (test id `review-more`) is the last child of the cards' `<section>`. It replaces `#review-pager`, the range and Previous / Next. It holds the `rel="next"` link with `hx-get` of the same address, `hx-trigger="intersect once rootMargin:600px, click"`, `hx-target="#review-more"`, `hx-swap="outerHTML"`, a loading indicator, and the `Couldn't load more` text with **Try again** (hidden until `app.js` sees `htmx:sendError`, `htmx:responseError` or a timeout from it). For an HTMX request with `HX-Target: review-more`, `GET /review` returns `review/_more.html`: the cards and, if there is more, a new `#review-more`. Without JavaScript the link opens the next 50 as a page. `intersect` is used, not `revealed`, so that a list shortened by saves loads without a scroll.

**Saves cover the whole list.** `review.page_snapshot(session, page=None)`: with no page it records every open card (key, element id, member ids and categories) from one light query. The routes use that. `card_changes` compares from the same light rows and loads full records only for the saved and the changed cards. An out-of-band swap for a card that is not on screen finds no target and is ignored by HTMX; that card arrives current when it is loaded.

**Empty and reload states.** The server no longer knows what is on screen. A save answers with the empty state (which replaces `#review-list`, `#review-more` included) only when nothing is left to review. When cards remain, the next load brings them. The page holds a hidden `reload-note`; `app.js` shows it after a swap leaves no card and no `#review-more` while the count is above 0. Nothing reloads or moves by itself.

**Delete.** Two CSRF-protected POSTs, both declared before `/review/{transaction_id}`, both taking `transaction_ids` (joined with `.`, ADR-009) and `page`, both working as plain forms:

| Route | Use |
|---|---|
| `POST /review/delete/ask` | The question: a dialog fragment into `#dialog` with HTMX, else a page. Changes nothing. One open id: the existing delete question (description, date, amount). Several: `Delete all N transactions from <merchant>?` |
| `POST /review/delete` | Deletes those of the ids that are still open (none: 404). One commit. |

POST is used for the question so that a large group's ids never go into an address. Each card gets Delete forms beside its Hide forms (siblings of the save form, never inside it): one on a single card, one per group row and **Delete all**. An HTMX delete answers like a hide: snapshot first, then `card_changes`, the `review-changed` count and a toast without Undo (`Deleted · <description>, <amount>`; for a group, `Deleted · <merchant>, N transactions, <total>`). The question's form targets the card's element id and `app.js` closes the dialog on success. Without HTMX it redirects to the page.

Delete is the same permanent delete as the drawer's: flags go by the foreign key's cascade, no rule, sweep or check runs. Deleting several uses one repository function, `delete_visible(session, ids)`, chunked and `VISIBLE` (ADR-011), shared with bulk delete (ADR-013).

## Consequences

- AT-088 and the other review acceptance tests pass unedited: the driver follows `rel="next"` and finds save and hide forms by their exact actions.
- A load can show fewer than 50 cards when a repeat is dropped.
- Without JavaScript, a group that lost its newest member shows where it now sorts, which may be the next page.
- A save reads three columns of every open transaction. A learned rule can return many re-rendered cards.
- Integration tests of the range, Previous / Next, `review-pager`, the server's reload note and the exact next address are updated.

## Alternatives Considered

- **Keep offset pages and scroll:** skips cards after any removal, which the PRD forbids.
- **Send the loaded keys with each load request:** exact without client work, but the address grows without limit.
- **A snapshot of only the loaded range, posted by each card form:** changes the save forms the driver reads and needs `app.js` to keep hidden fields current.
- **Delete question as `GET ?ids=`:** a large group makes a very long address.
- **Native `hx-confirm` / `confirm()`:** no styled dialog and nothing without JavaScript.
