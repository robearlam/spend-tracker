# ADR-009: Review cards grouped by merchant

Date: 2026-12-22

## Status

Accepted (RUN-2026-12-22-PROJECT-ARCHREV)

## Context

Increment 2 (`factory/prds/002-change.md`) shows a merchant with two or more open (flagged, unreviewed) transactions as one group card on `/review`. A merchant with one keeps today's card and route. No data migration or stack change is allowed, and every earlier acceptance test must pass unedited. No earlier ADR covers the review list; ADR-002 (layers, one unit of work), ADR-004 (data) and ADR-005/006 (UI, CSP) still hold.

Two things in the code get in the way. A categorising write deletes every `uncategorised` flag of a categorised transaction, so a group Undo would not bring those transactions back. And AT-060 drives three transactions of one merchant through the shared driver `tests/support/site.py`, which only reads single cards.

## Decision

**Grouping is computed on read.** The card key is `merchant_key(merchant)` (`st_key` in SQL). Nothing about a group is stored.

**The list is paged by card, in SQL.** `db/repositories/flags.py` picks each key's newest open row (`(date, id)` descending, by window function), orders cards by that pair and applies the limit to cards. A second query loads every open member of the page's keys, oldest first. Queries stay a fixed number per page, never one per card or member.

`services.review.review_items(session, currency, page)` keeps its signature. `ReviewPage.items` holds `ReviewItem` (one open transaction) or `ReviewGroup` (two or more). `ReviewPage.total` still counts transactions; `pagination.total` counts cards. `unreviewed_count` is unchanged.

**Group save and undo are new routes.** `POST /review/group` and `POST /review/group/undo`, declared before `/review/{transaction_id}`. The single-card routes and form do not change.

- The members travel in one hidden field, `transaction_ids`, joined with `.`. One field per id would hit Starlette's 1,000-field limit, and `.` is not percent-encoded, so the 64 KB form limit allows several thousand ids.
- A save acts on the submitted ids that are still open (none: 404). `reviewed` or a chosen category marks them all reviewed. One commit.
- A blank `category_id` (`Keep current categories`, offered when members differ) leaves categories alone. A chosen category that differs from any member's is set on every member as the user's own choice. The rule is learned once and `recategorise_matching` runs once, through a many-transaction step in `services/rules.py` that `set_user_category` shares.
- Note: when the members' stored notes all match, the field is pre-filled and behaves as on a single card. When they differ it starts empty; blank keeps each note and typed text replaces them all.
- Undo clears `reviewed` on exactly the ids the toast carries. Categories, notes and rules stay.

**A group save keeps its members' flags.** Before a group save applies a category (and so before any sweep), it changes its members' `uncategorised` flags to the code `uncategorised_kept`. The sweep matches only `uncategorised`, so these rows survive this save and later ones, and Undo only has to clear `reviewed`. The code is a new value in an existing column, so no migration. It is worded and drawn as `uncategorised` (the service maps it before building reasons) and is left out of the import summary and its flagged total. Single-card saves do not convert: their Undo behaves as today.

**Markup.** The single card is byte-for-byte today's. The group card is `review/_group.html`:

- `article` with `data-testid="review-group"` and `id="review-group-<first 16 hex of sha256(merchant_key)>"`, stable while the group shrinks;
- `merchant`, `group-count` (`3 transactions`), `group-total` (signed sum, refunds subtracted);
- one `review-group-row` per member with `data-id`, holding `description`, `<time>`, `amount`, `kind`, an `sr-only` `category` and its `review-reason` chips;
- one form (`action="/review/group"`) with `csrf_token`, `note_included`, `page`, `transaction_ids`, `category_id`, `note`, `remember_rule`, `rule_keyword` and Mark reviewed. It works as a plain POST, with no inline script or style.

**In-place updates compare cards.** The page snapshot records, per card key, its element id and its members with their categories. After any reviewing save (single or group), each card of the snapshot is compared with the database: gone is deleted out of band; changed is re-rendered out of band over the old element id (`hx-swap-oob="outerHTML:#<old id>"` when a group has become a single card). The card that was submitted is answered in the main swap with whatever its key now is (nothing, a single card or a group). The empty and reload states count cards left on the page.

**The test driver reads both shapes.** `Site.review_items` returns one `TxRow` per open transaction in page order, from single cards and group rows (merchant from the group). `Site.review_update(row, ...)` submits the form of the card holding `row`, which for a grouped row is the group's form and therefore acts on the whole group, as the page does. What both return is unchanged, and `review_count` is untouched. New helpers go in `tests/support/html.py`. The task that renders group cards makes this driver change, or AT-060 fails.

## Consequences

- AT-054 to AT-060 pass unedited.
- A transaction categorised by a group save keeps a flag row. It shows nowhere while reviewed. If undone, it lists with `Couldn't categorise` although it now has a category, until it is reviewed again.
- One press changes many transactions, and Undo does not restore categories or notes (accepted by the PRD).
- A page of 50 cards can hold many rows; there is no cap on group size.
- Integration tests that expect one card per transaction for one merchant are updated.

## Alternatives Considered

- **Group in Python after loading every open transaction:** simpler, but loads the whole backlog on each view and save.
- **One `/review/group` form identified by merchant name:** would also act on transactions that arrived after the page was loaded.
- **Make the sweep skip reviewed transactions:** an undone transaction would be swept by the next categorising write.
- **A new column or table for "keep this flag":** needs a migration, which the PRD rules out.
- **Re-add deleted flags on Undo:** the next sweep deletes them again, and Undo cannot know which were deleted.
- **Swap the whole list after each save:** simpler, but discards what the user typed on other cards.
- **Hidden per-member single cards so the old driver keeps working:** duplicate forms on the page for the sake of a test.

## Amendment (increment 4, Hide)

Added by RUN-2026-12-22-PROJECT-ARCHREV; see ADR-011 for hidden rows and the hide routes. This replaces "the single card is byte-for-byte today's" and the group card's "one form". The rest stands.

- Each card gains Hide controls. A single card has one Hide form. A group card has a Hide all form and one Hide form per row. Each posts `csrf_token`, `transaction_ids` and `page` to `/review/hide`.
- Hide forms are siblings of the card's save form, never inside it (forms cannot nest). A button may be placed elsewhere with the `form` attribute. The save forms, their actions and their fields do not change, so the driver in `tests/support/site.py` still finds them.
- A hidden transaction is not open. An HTMX hide answers like a reviewing save: page snapshot first, then `card_changes` keyed by the hidden rows' merchant, so a group left with one transaction becomes a single card. Without HTMX it redirects to the page.
- The toast reads `Hidden · <description>, <amount>`; for Hide all, `Hidden · <merchant>, N transactions, <total>`. Its Undo posts the hidden ids to `/review/hide/undo` and reloads the list.
- Integration tests that count one form in a group card are updated.

## Amendment (increment 5, continuous list)

Added by RUN-2026-12-24-PROJECT-ARCHREV; see ADR-012. It replaces the paged list in the browser, "`review_items` keeps its signature" (a keyword-only `after` is added), the comparison of one page's cards after a save (now every open card), and "the empty and reload states count cards left on the page". Cards gain `data-card-key` and Delete forms. Grouping, ordering and the save and undo routes stand.
