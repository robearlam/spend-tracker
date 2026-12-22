# Task Plan — T035: Group a merchant's review cards into one and review them together

Task: T035
Run: RUN-2026-12-22-T035-PLAN
Date: 2026-12-22

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

On `/review`, a merchant with two or more open (flagged, unreviewed) transactions shows as one group card. One category, note, "Just this once" choice and **Mark reviewed** press act on every transaction in it. Merchants with one open transaction keep today's card. Group Undo is T036.

## Acceptance Criteria <!-- required -->

PRD acceptance tests turned on: **AT-082, AT-083, AT-084, AT-085, AT-086, AT-087, AT-088** (`tests/acceptance/test_f05_review_groups.py`, delete the `@pytest.mark.skip(reason=PENDING_GROUPS)` decorators only; the `PENDING_UNDO` test stays skipped). AT-054 to AT-060 stay passing with `test_f05_anomalies.py` unedited.

Listing
1. Open transactions whose `merchant_key(merchant)` matches are one card when there are two or more; a single one renders the same markup as today.
2. Cards are ordered by their newest member's `(date, id)` descending; group rows are oldest first by `(date, id)`.
3. Pages hold 50 cards and never split a group. "To review" count and nav badge count transactions; the pager range counts cards. A page view runs a fixed number of queries, whatever the number of cards or members.

Group card
4. Shows merchant name, `N transactions`, signed total (refunds subtracted); per row date, description, type tag, amount and that row's reason chips; one category picker, note, rule offer and Mark reviewed. It matches the single card's look, and rows stack below 768 px.
5. Members with one shared category pre-select it. Differing categories start the picker on `Keep current categories`, and the rule offer stays hidden (with JavaScript) until a category is chosen.
6. Members with one shared note (including none) pre-fill the field. Differing notes start it empty.

Group save
7. Acts only on submitted ids that are still open; none open is 404. A transaction not in `transaction_ids` stays listed.
8. A chosen category differing from any member's is set on every member as `categorised_by = user` (hand-categorised ones too), marks them reviewed, learns one rule (unless unticked) and runs one re-categorisation pass. Blank leaves categories alone and makes no rule.
9. Notes: pre-filled field behaves as on a single card (text replaces, blank clears). Field that started empty because notes differ: blank keeps each, text replaces all.
10. Unknown category or keyword over 255 characters: 400, the group card again with the message and typed values, nothing changed. This shows with and without JavaScript.
11. Success over HTMX: group card goes, "Marked reviewed" toast with merchant, transaction count and total (no Undo), badge and tab count update. Without JavaScript: 303 to `/review` (with `?page=N` when N > 1).
12. Missing CSRF token is 403; logged out is a 303 to `/login`. No inline script or `style=`; logs carry counts only.
13. A group of several hundred saves in one request, with the same number of SQL statements as a small group.

In-place updates
14. After any reviewing save (single or group), other cards on the page that are gone are removed, changed ones are re-rendered over their old element (including group to single), and the submitted card's place shows whatever its merchant now has open. Empty and reload states count cards left on the page.

Overall
15. `factory/validate all` passes; `review` and `review-phone` screens show a group card beside single cards.

## Design <!-- required -->

### UI: `review/_group.html` (new)

Same `article` classes as `_card.html` (copy them), context variable `item` (a `ReviewGroup`) plus `categories`, `currency`, `date_format`, `page_number`, `card_form`, `oob`.

- `article id="{{ item.element_id }}" data-testid="review-group"`, with the optional `hx-swap-oob="{{ oob }}"`.
- Header (flex, like the single card): left `data-testid="merchant"` (mono, bold, `break-words`) over `data-testid="group-count"` (small muted, `3 transactions`); right `data-testid="group-total"` in the single card's amount style, through `money`; `text-ui-positive` only when the total is negative.
- `ul` with `divide-y divide-ui-border`, one `li data-testid="review-group-row" data-id="..."` per member: `<time datetime>` with the `date` filter, `tx_type_tag` (test id `kind`), `data-testid="description"` (mono, `break-words`), `data-testid="amount"` (tabular, refund shown as on the single card: negative and green), `sr-only aria-hidden` `data-testid="category"`, and `reason_chip`s. From `md` up: description, meta and chips on the left, amount right aligned. Below `md`: everything in one column, nothing overflowing at 390 px.
- One form: `method="post" action="/review/group" data-edit-form data-swap-errors hx-post="/review/group" hx-target="closest [data-testid=review-group]" hx-swap="outerHTML" hx-disabled-elt="find button[type=submit]"`. Fields, all `input`s except the select: `csrf_token`, `note_included` (`1` when `item.notes_match`, else empty), `page`, `transaction_ids` (hidden, ids joined with `.`), `category_id`, `note`, `remember_rule`, `rule_keyword` (pre-filled with the merchant, `maxlength="255"`), and `button name="reviewed" value="1" data-testid="mark-reviewed"` "Mark reviewed".
- Grid, labels, classes and rule offer panel as on the single card. Field ids `category-{{ item.element_id }}` and `note-{{ item.element_id }}`. Hint: "Untick for Just this once: only these transactions change." `data-offer-category` falls back to `the chosen category` when none is selected.
- `data-swap-errors` is what makes `app.js` swap the 400 answer in.

### UI: other templates and script

- `macros/category_select.html`: new argument `keep_label=""`. When set, the first option is `<option value="">{{ keep_label }}</option>`, selected when `selected` is none, and then the disabled "Choose a category" is not added for a none selection. An unknown chosen id (`selected == 0`) still shows "Choose a category". Output without `keep_label` is unchanged. The group passes `Keep current categories` only when `item.category_id` is none, with `original={"id": "", "name": keep_label}`.
- `static/js/app.js` `syncEditForm`: the dot must remove any `cat-N` class and add one only if the option has `data-colour` (today's `replace` cannot colour a dot that starts with no `cat-N`, nor clear it on return to Keep).
- `review/_card.html`: the only change is `hx-swap-oob="{{ oob }}"` inside the existing `{% if %}`. Rendered page markup is unchanged.
- `review/index.html`: include `"review/_group.html" if item.grouped else "review/_card.html"`; `card_forms.get(item.element_id)`.
- `review/_group_toast.html` (new): same structure and classes as `_reviewed_toast.html` without the form. Text: `Marked reviewed · <merchant>, <n> transactions, <signed total>`, plus `, note "..."` when all acted members end with the same non-empty note; `1 transaction` in the singular. Keep `data-testid="toast"` and `toast-detail`.
- `review/_reviewed.html`: takes `toast_template`, `saved` (card or none, rendered as the main content without `oob`), `removed_ids` (element ids), `changed` (pairs of old element id and card), `list_state`, `reload_url`. A removal is exactly `<div id="{element_id}" hx-swap-oob="delete"></div>`. A changed card gets `oob = "true"` when its element id is unchanged, else `"outerHTML:#<old id>"`.

### Routes

`POST /review/group`, declared **before** `/review/{transaction_id}` (otherwise `group` fails the int path parameter). Form: `transaction_ids`, `category_id`, `note`, `note_included`, `reviewed`, `remember_rule`, `rule_keyword`, `page`, all optional strings. Parse ids by splitting on `.` and keeping ASCII-digit parts of at most 18 characters, de-duplicated. Note handling is the single route's line (`note_included` empty reads as missing, so a blank note then means "keep").

| Outcome | Answer |
|---|---|
| nothing open among the ids | 404 |
| `SpendTrackerError` | 400: HTMX gets the card fragment with `card_form` (category_id, note, note_included, keyword, remember, error); plain post gets the full page |
| not HTMX, success | 303 to the list page |
| HTMX, not reviewed (no category change, no `reviewed`) | the merchant's card fragment, no `HX-Trigger` |
| HTMX, reviewed | `_reviewed.html` with the group toast and `HX-Trigger: {"review-changed": {"count": N}}` |

The single-card route keeps its inputs, statuses and toast (with Undo). Its re-rendered card (refusal, note-only save) is now whatever card its merchant has: single or group.

### Data model

No change and no migration.

## Approach <!-- required -->

ADR-009: group on read, page by card in SQL, one new save route, compare cards for in-place updates.

**`db/repositories/flags.py`.** "Open" means `reviewed` false and `id` in `select(Flag.transaction_id)`.
- `open_card_count(session) -> int`: `count(distinct st_key(merchant))` over open rows.
- `open_card_keys(session, limit, offset) -> list[str]`: subquery with `row_number()` over `partition_by=st_key(merchant)`, `order_by=(date desc, id desc)`; keep row 1, order by `(date, id)` descending, limit and offset.
- `open_members(session, keys) -> list[FlaggedTransaction]`: `_flagged_select()` for open rows with `st_key(merchant).in_(keys)`, ordered `(date, id)` ascending. Python derives each record's key with `merchant_key(record.merchant)` (same function as `st_key`).
- `open_transactions(session, ids) -> list[Transaction]`: ORM rows that are open, ascending.
- Delete `unreviewed_page`, `unreviewed_one`, `open_category_ids` (no other users). `flagged_transaction` stays.

**`services/review.py`.**
- `ReviewItem` gains `grouped: ClassVar[bool] = False` and an `element_id` property (`review-card-{id}`).
- `ReviewGroup` (frozen, slots): `key`, `merchant` (newest member's spelling), `items` (oldest first), `category_id: int | None` (none when they differ), `category_name`, `colour_index`, `note: str` (shared, else empty), `notes_match: bool`, `total_minor` (refunds negative); properties `element_id` (`review-group-` + first 16 hex of `sha256(key)`) and `transaction_ids`; `grouped = True`. `Card = ReviewItem | ReviewGroup`.
- One builder `_cards(session, money, records, keys) -> list[Card]` in `keys` order, calling `flags_for` once for all records.
- One paging helper (count cards, clamp, fetch keys) used by both `review_items` and `page_snapshot`. `ReviewPage.items: tuple[Card, ...]`, `total` = `unreviewed_count`, `pagination` over card count.
- `card_of(session, currency, ids) -> ReviewCard(item: Card, categories)`: the card of the merchant of the newest open id; `TransactionNotFoundError` if none. Replaces `review_card`.
- `PageSnapshot(cards: dict[key, CardSnapshot(element_id, members: tuple[(id, category_id), ...])])` in page order.
- `card_changes(session, currency, snapshot, saved_key) -> CardChanges(saved: Card | None, removed: tuple[element_id], changed: tuple[(old_element_id, Card)])`. One `open_members` call over the snapshot keys plus `saved_key`; `saved_key` is excluded from removed and changed; changed means element id or members differ. Replaces `sibling_changes`.
- `CardResult` gains `key` (the acted transaction's merchant key).
- `update_group(session, clock, ids, *, category_id, note, reviewed, remember_rule, rule_keyword) -> GroupResult(reviewed, remaining, key, summary: GroupSummary(merchant, count, total_minor, note))`. Order: load `open_transactions` (none: not found); `changed = category_id is not None and any member differs`; validate category exists and, if remembering, keyword length; only then write. Note (if not none) to every member; `rules.set_user_categories` if changed; `reviewed = True` on all if `reviewed or changed`; build summary; one commit; log the count only. `key` and `merchant` come from the newest acted member.

**`services/rules.py`.** `set_user_categories(session, clock, found: Sequence[Transaction], category_id, *, remember_rule, keyword, merchant, merchant_before) -> CategoryChange`: assign category and `categorised_by = user` to all, flush once, then the existing keyword-equals-merchant check, one `learn_rule`, one `recategorise_matching(exclude_id=None)` (members are already `user`, which the candidate query excludes), one `clear_resolved_uncategorised`. `set_user_category` becomes a call with `[found]`, `merchant=found.merchant`; its signature and behaviour are unchanged.

**`web/routes/review.py`.** Both save routes: take the snapshot before saving, then share one helper that calls `card_changes(..., result.key)` and renders `_reviewed.html`. `left_on_page = (other snapshot cards - removed) + (1 if saved else 0)`, fed to the existing `_list_state`. `_render_card` picks `_group.html` or `_card.html` from `item.grouped` and keys `card_forms` by `element_id`. Also fix the `unreviewed_count` docstring ("the number of cards" is no longer true).

**Test driver (`tests/support/site.py`).** `review_items`: flatten `_review_cards(html)` rows, keeping the paging loop. `review_update`: on each page, use `/review/{row.id}` if that form exists, else `_group_form(html, row.id)`; post to the matching action, adding `transaction_ids` for a group; take the other fields as now (`remember_rule` only if present). Signatures and returns unchanged. `review_pages`, `_group_form` and the HTML helpers already exist.

Do not touch: merchant derivation, flagging, the single route's form, T036's `uncategorised_kept` and undo route.

## Slices <!-- required -->

1. `rules.set_user_categories` extracted; existing tests pass unchanged.
2. Card queries and listing: repository functions, `ReviewGroup`, `review_items`, `_group.html`, `index.html`, `category_select` `keep_label`, driver `review_items`; unit tests for grouping, order and paging.
3. Group save: `update_group`, `card_of`, `POST /review/group` (success, refusal, plain post), driver `review_update`.
4. In-place updates: `page_snapshot`, `card_changes`, `_reviewed.html`, `_group_toast.html`, `_card.html` oob value, both routes.
5. `app.js` dot fix; browser tests.
6. Enable AT-082 to AT-088, update old tests, add the screens row, run `factory/validate all` and `screens`, compare `review.png` and `review-phone.png`.

## Test Plan <!-- required -->

| Criteria | Tests |
|---|---|
| 1-4 | AT-082, AT-087, AT-088; unit: case and space variants of a merchant group together, order with same-date ties, group of 2 at the page boundary, totals with refunds, element id stable as the group shrinks, one reviewed or unflagged twin leaves a single card; query count for `review_items` equal for few and many groups and members |
| 5, 6, 9 | AT-085, AT-086; unit: shared and differing category and note; differing notes with blank keeps each, text replaces all; shared note blank clears; integration: rendered `note_included` value and Keep option |
| 7, 8 | AT-083, AT-084, AT-060; unit: hand-categorised member overwritten, one learned rule, edited keyword makes a keyword rule, blank category makes none, reviewed and unknown ids ignored, later-flagged transaction stays listed, none open raises |
| 10 | Integration and unit: unknown category and 256-character keyword give 400 with typed values, nothing changed, both HTMX and plain |
| 11, 12 | Integration: success HTMX and plain (with page 2), logged out, missing CSRF 403 (add `/review/group` to both parametrised lists), malformed or empty `transaction_ids` 404, toast text and no undo form, `caplog` without merchant, description, amount or note; no `style=` or inline script on a page with a group |
| 13 | Integration: seed 300 members with `tests/support/rows.insert_rows` (flags too), count `before_cursor_execute` on the app's engine for the save, equal to the count for 3 members; all members uniform so the ORM flush batches |
| 14 | Integration: after a single save and after a group save using a keyword rule that spans other merchants: a card removed, a single re-rendered, a group re-rendered, a group turned single (`outerHTML:#review-group-...`), empty and reload states; submitted merchant still having open rows gets its card in the main content |
| 4, 5, 11 (browser) | No console errors: group offer hidden until a category is chosen, dot follows the choice and clears on Keep; Mark reviewed removes the group, shows the toast and updates the badge; rows visible with no horizontal scroll at 390 px |
| 15 | `factory/validate all`, `screens` |

Old tests to update (same-merchant assumptions; keep each test's intent):
- `test_review_routes.py`: `UNKNOWN SHOP 000..050` is one merchant, so give distinct letter suffixes (the pagination, last-card-of-page, `_fifty_one` and normal-GET tests). The `TWINS` tests (twin removed, sibling re-rendered, list emptied) move to cards of different merchants swept by a shared keyword rule, or to group saves. The 50-row `ACME` reload-note test uses 50 distinct merchants matched by a shared keyword, plus the older one (49 deletes, as now).
- `test_review_browser.py`: the twin test becomes the group browser test and a different-merchant sibling removal.
- `test_review_service_tidy.py`: snapshot and sibling tests use `card_changes`; `review_card` calls become `card_of(..., [id])`; `items[0]` assertions stay for single cards.
- `test_review_service.py`: `review_card` calls become `card_of`.
- `tests/screens/test_screens.py`: add `("2026-11-12", "ACME WIDGETS PTY", "19.50")` to `FLAGGED_PAYMENTS`.

## Risks

- A stale page whose group shared one category posts that category; if a member was changed elsewhere since, it now differs and the old value is set on all. This follows ADR-009's rule.
- The driver's `_group_form` and `form_by_action` read only `input` and `select`: every group form value must be one of these, and the form's `action` must be exactly `/review/group`.
- Re-rendering a changed sibling card discards text typed on it (as today).
- `st_key` in the window and `IN` clauses is a full scan of open rows with a Python function; acceptable for one user's backlog.
- New utility classes need `factory/validate build` before screens and browser tests.

## Decisions

- The group form's `note_included` is `1` only when the members' notes matched at render time and empty otherwise, so a blank note never wipes notes the user saw as differing, even if members have since dropped out.
- A group save acts on every submitted open id even if a rename has since split their merchants; the main card, rule merchant and toast name come from the newest acted member, and other cards are handled by the page comparison.
- A group's displayed merchant and pre-filled keyword use the newest member's spelling.
- The group toast is its own partial and includes the note when all acted members share one, matching the single toast.
- The group form carries `data-swap-errors` so a refused save shows with JavaScript; the single card is left as it is.
- Unparseable parts of `transaction_ids` are ignored, and no usable open id answers 404, so bad input never gives a 500.
- The group total is green only when negative.
