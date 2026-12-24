# Task Plan — T044: Delete on the Review page's cards

Task: T044
Run: RUN-2026-12-24-T044-PLAN
Date: 2026-12-24

## Goal <!-- required -->

A person on Review can permanently delete a single card's transaction, one row of a group, or a whole group, after a confirmation. The list, counts and totals update in place, and without JavaScript the same actions work as plain pages and forms (ADR-012).

## Acceptance Criteria <!-- required -->

1. A single card has one **Delete** button (`review-delete`). A group card has one **Delete** (`review-delete`) per row and one **Delete all** (`review-delete-all`). Each is its own `<form method="post" action="/review/delete/ask">` with hidden `csrf_token`, `transaction_ids` (joined with `.`) and `page`. No form is inside another, and the save form stays separate.
2. `POST /review/delete/ask` changes nothing. With `HX-Request` it returns a dialog fragment, otherwise a full page.
   - One open id: title `Delete this transaction?`, the description, date and amount (a refund is negative), and `This can't be undone. Importing the statement again brings it back.`
   - Several: title `Delete all N transactions from <merchant>?` (N = ids still open, merchant as the newest of them spells it) and `This can't be undone. Importing their statements again brings them back.`
   - Both have a **Cancel** link to `/review` (or `/review?page=N`) and a **Delete** button in a form posting hidden `csrf_token`, `transaction_ids` (open ids only) and `page` to `/review/delete`.
3. `POST /review/delete` permanently deletes those of the ids that are still open (visible, flagged, unreviewed) in one commit. Other ids, including hidden and reviewed ones, are left alone.
4. Both routes answer 404 when no id is open, 403 without CSRF, and redirect an unauthenticated visitor. Both are declared before `/review/{transaction_id}`.
5. With `HX-Request`, the delete answers with the card changes: the card or row leaves, a group left with one becomes a single card, `review-changed` carries the new count, and the empty state shows when nothing is left. The toast reads `Deleted · <description>, <amount>` for one, or `Deleted · <merchant>, N transactions, <total>` for several (refunds subtracted), with no Undo. Without it, 303 to `/review` or `/review?page=N`.
6. With JavaScript the dialog closes after a successful delete (and on a 404). Cancel or Esc closes it, changes nothing and returns focus to the button that opened it.
7. Flags go with the transaction, no rule or check runs, and re-importing the statement offers it again.
8. A delete before the next load never skips or repeats a card.
9. Controls work at 390 px (targets at least 44 x 44 px, no horizontal scroll), light and dark, with no CSP console errors.
10. `CHANGELOG.md` has an Unreleased "Added" line. AT-133 to AT-139 are enabled and pass; earlier review tests pass unedited.

PRD acceptance tests turned on: AT-133, AT-134, AT-135, AT-136, AT-137, AT-138, AT-139 (the seven tests in `tests/acceptance/test_f05_review_delete.py`).

## Design <!-- required -->

### HTTP routes and forms

| Route | Fields | Answer |
|---|---|---|
| `POST /review/delete/ask` | `csrf_token`, `transaction_ids`, `page` | HTMX: `review/_delete_dialog.html`; else `review/delete.html`; none open: 404 |
| `POST /review/delete` | same | HTMX: `review/_reviewed.html` with toast `review/_deleted_toast.html` and `HX-Trigger`; else 303; none open: 404 |

Parse ids with the existing `_ids` and page with `_number` / `_page_url`.

### Service and repository

- `db/repositories/transactions.py`: `delete_visible(session: Session, ids: list[int]) -> int`. Chunked by `_UPDATE_CHUNK`, `delete(Transaction).where(Transaction.id.in_(chunk), VISIBLE)`, returns the number deleted, no commit. T047 reuses it, so it knows nothing about Review. Flags go by the FK cascade (`PRAGMA foreign_keys=ON` is already set).
- `services/review.py`, two frozen dataclasses and two functions:
  - `delete_question(session, ids) -> DeleteQuestion`: `element_id`, `transaction_ids`, `count`, `merchant`, `description` (`original_description`), `date`, `amount_minor`, `type` (the last four from the newest open row). `element_id` is that of the merchant's card now: `_card_snapshot(key, queries.open_rows(session, [key])).element_id`. Raises `TransactionNotFoundError`.
  - `delete_rows(session, ids) -> DeleteResult`: `key`, `merchant`, `description`, `count`, `total_minor` (`signed_amount`). Uses `queries.open_transactions`, reads the values, calls `delete_visible` with the open ids, commits once, logs `Transactions deleted: %d` (count only). Raises `TransactionNotFoundError`, writing nothing.
- No sweep, check or rule call.

### Route flow for the delete

Same shape as `review_hide`: `snapshot = review.page_snapshot(session)` before deleting, then `delete_rows`, then for HTMX `_render_reviewed(..., key=result.key, remaining=review.unreviewed_count(session), toast_template="review/_deleted_toast.html", toast={"result": result})`. `_reviewed.html` needs no logic change (update its opening comment to mention Delete).

### UI

No mockup for these controls: use the existing buttons, `confirm_dialog` and cards.

- **`macros/delete.html`**: `delete_form(token, ids, page, label, testid, aria_label="", form_class="", button_class="")`, modelled on `hide_form`. The form has `action` and `hx-post="/review/delete/ask"`, `hx-target="#dialog"`, `hx-swap="innerHTML"`, `hx-disabled-elt="find button[type=submit]"`, `data-dialog-open`. It must start `<form method="post" action=` (an existing test reads that). The button is the Hide button's classes plus `text-ui-danger`.
- **Order:** the Delete form comes immediately before the Hide form everywhere, so the Hide form stays the last in each `<article>`.
  - `_card.html`: wrap both in `<div class="flex justify-end gap-3">` after the save form; on phones each form is `max-md:flex-1` and each button `max-md:w-full` (drop `flex justify-end` from the hide form's `form_class`).
  - `_group.html`, each row: wrap both in `<div class="flex gap-2">` in the amount column; `aria-label="Delete <description>, <amount>"`, button `px-4 max-md:min-w-11`.
  - `_group.html`, foot: the same wrapper for **Delete all** then **Hide all**.
- **`index.html`**: add `<div id="dialog"></div>` in the content block, after (outside) the `[data-review]` div.
- **Shared summary:** move the description/date/amount box from `transactions/_delete_form.html` into a macro `delete_summary(description, date, amount_minor, type, currency, date_format)` in `macros/delete.html`, keeping `data-testid="delete-description"` and the same markup. The transaction form's output must not change.
- **`review/_delete_form.html`**: the confirm form (`method="post" action="/review/delete"`, the three hidden inputs), the summary box when `count == 1`, the sentence, then Cancel (`data-dialog-close`, to `_page_url(page)`) and Delete, styled as in the transaction form. Only when `in_dialog`: `hx-post="/review/delete"`, `hx-target` set to `#` followed by the question's `element_id`, `hx-swap="outerHTML"`, `hx-disabled-elt="find button[type=submit]"` and `data-dialog-submit`. The full page must carry no `hx-` attributes, because its target does not exist there.
- **`review/_delete_dialog.html`**: `confirm_dialog(title, back_url)` around the form. **`review/delete.html`**: extends `frame.html`, `active="review"`, `h1` = the title, modelled on `transactions/delete.html`. Build each title as one string so it renders as one text node.
- **`review/_deleted_toast.html`**: copy `_hidden_toast.html` without the Undo form; bold word `Deleted`, same `toast` and `toast-detail` test ids, so the existing 8 s fade applies.

### `static/js/app.js`

1. In the `htmx:beforeRequest` dialog-opener listener: if the `[data-dialog-open]` source is a form, set `dialogOpener` to its submit button (a form cannot take focus). Links behave as before.
2. New `htmx:afterRequest` listener: if `event.detail.elt` matches `[data-dialog-submit]` and the request succeeded or answered 404, call `.close()` on its closest `dialog[data-modal]`. The existing `close` handler empties `#dialog` and the existing `responseError` handler shows the 404 toast.

No change to the load, de-duplicate, reload-note or out-of-band filtering code.

## Approach <!-- required -->

Delete follows Hide exactly (snapshot, change, `card_changes`, toast), so T043's whole-list comparison and load position handle cards leaving with no new logic (criterion 8). The only new pieces are the question step, one repository function and a toast.

Files affected:

- `src/spend_tracker/db/repositories/transactions.py`
- `src/spend_tracker/services/review.py`
- `src/spend_tracker/web/routes/review.py`
- `src/spend_tracker/web/templates/macros/delete.html` (new)
- `src/spend_tracker/web/templates/review/`: `_card.html`, `_group.html`, `index.html`, `_reviewed.html` (comment), new `_delete_form.html`, `_delete_dialog.html`, `delete.html`, `_deleted_toast.html`
- `src/spend_tracker/web/templates/transactions/_delete_form.html` (use the macro)
- `src/spend_tracker/web/static/js/app.js`
- `CHANGELOG.md`, tests

`tests/support/site.py` already has the driver methods. No migration and no new dependency.

## Slices <!-- required -->

1. `delete_visible`, `delete_question`, `delete_rows`, with unit tests.
2. The two routes, the question templates, the shared summary macro and the toast, with route tests.
3. The Delete forms on the cards, `#dialog`, `app.js`, with browser tests. Run `factory/validate build`, because new utility classes need the CSS rebuilt.
4. Delete the seven `skip` decorators, add the `CHANGELOG.md` line, run `factory/validate all` and look at the `review` and `review-phone` screens.

## Test Plan <!-- required -->

**Unit** (new `tests/unit/test_review_delete_service.py`, `db_session`, `FakeClock`):
- `delete_visible`: deletes the given rows and their flags, skips hidden and unknown ids, returns the count, works across more than one chunk (criteria 3, 7).
- `delete_question`: one and several ids; stale ids dropped; `element_id` is the group's for one row of a group and `review-card-<id>` for a single; writes nothing (2).
- `delete_rows`: skips reviewed, hidden and unflagged ids; total with a refund; none open raises and changes nothing; learned rules unchanged (3, 5, 7).

**Integration** (new `tests/integration/test_review_delete_routes.py`):
- Forms on a single card and a group: ids, `page`, CSRF, counts of `review-delete` and `review-delete-all`, no nesting, Hide form still last (1).
- Ask: fragment with HTMX and page without; both wordings; refund amount negative; Cancel URL on page 1 and 2; no `hx-post` on the full page; database unchanged (2).
- Delete: HTMX single, group row (answers the single card), Delete all, group toast wording, `HX-Trigger` count, empty state for the last card, no Undo; plain post 303 to the right page (5).
- 404 for none open on both routes, 403 without CSRF, redirect when logged out, logs carry counts only (4).

**Browser** (added to `tests/integration/test_review_browser.py`, recording console problems):
- Delete one group row in place: single card appears, count and badge fall, toast, a note typed on another card stays; dialog gone (5, 6, 9).
- Cancel and Esc return focus to the Delete button (6).
- At 390 px, dark scheme: Delete buttons at least 44 x 44, no horizontal scroll, Delete all works (9).

**Acceptance** (delete the decorator only):

| Test | Criteria |
|---|---|
| `..._delete_on_a_single_card` | 1, 3, 5, 7 |
| `..._asks_first_and_cancel_changes_nothing` | 2 |
| `..._delete_one_row_of_a_group_leaves_a_single_card` | 1, 3, 5 |
| `..._delete_all_on_a_group` | 1, 3, 5 |
| `..._importing_again_brings_a_deleted_transaction_back` | 7 |
| `..._deleting_before_scrolling_never_skips_a_card` | 8 |
| `..._the_delete_question_can_be_cancelled_or_confirmed_in_place` (browser) | 6 |

Existing review, Hide and transaction delete tests run unedited (10). Criterion 9's light and dark look is also checked on the screens.

## Risks

- `test_review_hide_routes.py` requires the Hide form to be the last form in each card; putting Delete after it breaks that test.
- If the card on screen no longer matches the database (changed in another tab), the question's `hx-target` may not exist and HTMX then sends nothing. Cancel and reload recovers; nothing is deleted by mistake.
- The extra buttons on a group row are tight at 390 px; the phone browser test checks it.
- After a delete the opening button is gone, so focus is not restored to anything specific, as with Hide today.

## Decisions

- The Delete form comes just before the Hide form, in the page and on screen: an existing Hide test requires the Hide form to stay last, and earlier review tests must pass unedited.
- The several-transactions question adds `This can't be undone. Importing their statements again brings them back.`: the PRD gives only the question, and both dialogs should warn that it is permanent.
- The dialog also closes on a 404: otherwise the "That item no longer exists" toast would sit behind the modal backdrop.
