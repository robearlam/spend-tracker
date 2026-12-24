# Task Plan — T047: Delete from a row, and delete many at once

Task: T047
Run: RUN-2026-12-24-T047-PLAN
Date: 2026-12-24

## Goal

On the Transactions page the user can delete a transaction from its row without opening it, and delete a whole selection (ticked rows, or every matching one) after a single question. Afterwards they are on the same timeframe and filters. Nothing is deleted before the confirmation, and a selection that no longer fits what was listed deletes nothing.

## Acceptance Criteria

1. **Row button.** Every `tx-row` holds one link with `data-testid="row-delete"`, to `/transactions/{id}/delete?next=<current_url, encoded>` (the same `current_url` as the edit link), with `data-dialog-open`. Repayments have it too.
2. **Phone.** At 390 px the row button is at least 44 x 44 px, does not overlap the edit link's own box, and tapping it opens the question, not the drawer. The page does not scroll sideways.
3. **Row question.** The existing question opens (description, date, amount, Cancel, Delete). Cancel leads to the listed address and changes nothing. After Delete the user is on the same timeframe, filters and page, or the new last page.
4. **Bulk question.** The bulk bar has **Delete**. With N selected it asks `Delete N transactions?` and `This can't be undone. Importing their statements again brings them back.`: a dialog with JavaScript, a page without. It has a **Cancel** link to `next` and a form posting to `/transactions/bulk-delete` with the selection as hidden inputs. Asking changes nothing.
5. **Bulk delete.** Confirming deletes exactly the selection, repayments included, in one commit. Hidden transactions are never touched.
6. **Refusal.** An unknown or hidden id, an unusable posted value, or (all matching) a count that differs from `total` deletes nothing, at the question and at the delete. The user returns to `next` with the existing "Nothing was changed..." message.
7. **Afterwards.** The user is on the same timeframe and filters (the new last page if needed), nothing is ticked, and a toast says `2 transactions deleted.` (`1 transaction deleted.` for one). The message parameters are in none of the page's own links.
8. **Security.** Both new routes answer 403 without a CSRF token and redirect to `/login` when logged out. Both work as plain forms. Logs carry the count only.
9. AT-146, AT-147, AT-148, AT-152 and AT-155 are enabled and pass. AT-045 to AT-050, AT-149 to AT-151, AT-153 and AT-154 pass unedited.

## Design

### Routes (in `web/routes/transactions.py`)

| Route | Answer |
|---|---|
| `POST /transactions/bulk-delete/ask` | 200 with the question: `_bulk_delete_dialog.html` with `HX-Request`, else `bulk_delete.html`. Stale: `_leave` to `next` + `bulk=stale`. Nothing selected: `_leave` to `next`. |
| `POST /transactions/bulk-delete` | `_leave` to `next` + `bulk=deleted&n=N`; stale and nothing selected as above |

- `_leave` already gives `HX-Redirect` for HTMX and 303 for a plain form. `next` goes through `_safe_next`.
- Form fields are those of `/transactions/bulk-category` without `bulk_category`: `ids` (repeated), `all_matching`, `date_from`, `date_to`, `q`, `category`, `type`, `total`, `next`, `csrf_token`.
- The confirm form repeats them unchanged. `total` is the posted value, never recounted. When `all_matching` is set it sends `all_matching=1` and no `ids`.
- A `deleted` redirect adds no `to` and no `skipped`, so a custom range's `to` stays intact.

### Services (`services/bulk.py`)

```python
def count_selected(session: Session, selection: BulkSelection) -> int: ...


def delete_selected(session: Session, selection: BulkSelection) -> int: ...
```

Both use `_resolve` as it is, return 0 when nothing is selected, and raise `BulkStaleError`. `count_selected` only reads. `delete_selected` calls `queries.delete_visible`, commits once, logs the count and returns what `delete_visible` reports.

### UI

- **Row button:** `icon("trash", 14)` on desktop, 16 on phones; `aria-label="Delete <description>"`; the pencil's classes without its `after:` tap area, plus the focus ring. It has `hx-get`, `hx-target="#dialog"` and `hx-swap="innerHTML"`, like the drawer's Delete.
  - Desktop: its own `w-10` cell after the pencil, with a matching `sr-only` "Delete" header. The day-heading row's `colspan` becomes 7.
  - Phone: `size-11`, `relative z-10`, in grid column 3, row 2 (under the amount), right-aligned. The chevron keeps column 4.
- **Bulk bar:** Delete goes between Apply and Clear, as a secondary button with danger text and the bar's heights. It is a submit button with `formaction="/transactions/bulk-delete/ask"`, `hx-post` to the same address, `hx-target="#dialog"`, `hx-swap="innerHTML"`, `data-dialog-open` and `hx-disabled-elt="this"`. Apply stays the form's first submit button. The list form gains no hidden field (a test fixes its exact set).
- **Question:** `confirm_dialog(title, next_url)` around a shared `_bulk_delete_form.html`, following `review/_delete_dialog.html`, `delete.html` and `_delete_form.html`. The count is grouped (`1,234`). In the dialog only, the form has `hx-post` and `hx-disabled-elt="find button[type=submit]"`. It has exactly one button, named Delete; Cancel is a link with `data-dialog-close`.
- **Message:** `BulkNotice` gains the kind `deleted`, shown in the existing green toast.
- No data model or CLI change.

## Approach

Reuse what exists. `_resolve` already decides what a selection covers and refuses stale ones, `delete_visible` already deletes visible rows in chunks (flags go by cascade), and `app.js` already opens dialogs, closes them and returns focus. No JavaScript change is expected. htmx sends the enclosing form's fields when a button inside it posts, so the ticks, `all_matching` and the token travel without script.

The selection's form parameters move from `bulk_category_save` into one dependency (`Annotated[bulk.BulkSelection, Depends(_posted_selection)]`) used by all three bulk routes, so they cannot drift apart. A small helper adds the outcome parameters to `next`.

Files changed:

- `src/spend_tracker/services/bulk.py`
- `src/spend_tracker/web/routes/transactions.py`
- `src/spend_tracker/web/templates/transactions/index.html`
- `CHANGELOG.md`, `factory/backlog/acceptance.toml` (`enabled` flags of the five tests)
- Tests listed below

New files, in `src/spend_tracker/web/templates/transactions/`: `_bulk_delete_dialog.html`, `bulk_delete.html`, `_bulk_delete_form.html`.

## Slices

1. **Row delete.** The button, header cell, `colspan` and phone placement. Enable AT-146 to AT-148 by deleting their decorators; remove the `pytest` import if lint then reports it unused.
2. **Service.** `count_selected` and `delete_selected`, with unit tests.
3. **Routes and question.** The shared selection dependency (Apply unchanged), both routes, the three templates and the `deleted` message, with integration tests.
4. **Bulk bar.** The Delete button. Enable AT-152 and AT-155 the same way.
5. **Finish.** Browser tests, the `CHANGELOG.md` line under Unreleased, Added, then `factory/validate all` and a look at the `transactions` and `transactions-phone` screens.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | `tests/integration/test_transactions_routes.py`: every row, repayment included, has one `row-delete` link with the encoded `next`, for a month, a custom range and page 2 with filters |
| 2 | `tests/integration/test_bulk_browser.py`, at 390 px: button size, no overlap with the edit link's box, a tap opens the dialog and no drawer, Escape closes it, no sideways scroll, no console errors |
| 3 | AT-146, AT-147, AT-148; an integration test that deleting the only row of page 2 lands on page 1 |
| 4 | AT-152, AT-155; `tests/integration/test_bulk_routes.py`: dialog with `HX-Request` and page without, Cancel address, exact hidden fields for ticked rows and for all matching (`all_matching`, no `ids`), singular wording, nothing deleted by asking |
| 5 | `tests/unit/test_bulk_service.py`: ticked rows with a repayment; all matching over 60 rows with rows outside by date, search, category, type and hidden; flags go with their rows. Integration: 20,000 matching rows within the existing 2 second budget |
| 6 | Unit: run the existing refusal table against both new functions and compare the stored rows. Integration: a row added between question and confirmation (count differs) and a ticked row deleted meanwhile both delete nothing and show the message, over HTMX and as a plain form |
| 7 | Integration: toast for 1 and 2; month and custom range kept; message parameters in no link; deleting all of the last page shows the new last page. Browser: after a bulk delete the bar is hidden and nothing is ticked |
| 8 | Integration, both routes: 403 without a token, `/login` when logged out, unsafe `next` goes to `/transactions`, log text holds no description or amount |
| 9 | The acceptance suite, with no change to any assertion |

**Existing test to change:** `test_unusable_message_parameters_are_ignored` in `test_bulk_routes.py` lists `bulk=deleted&n=1` as unusable. This task makes it valid, so replace that case with `bulk=deleted`, `bulk=deleted&n=x` and `bulk=deleted&n=-1`.

## Risks

- **Same count, different rows.** With all matching, one row leaving and another arriving between the list and the confirmation keeps the count, so the new row would be deleted. ADR-013 fixes the count check. It takes a second tab or an import in between.
- **Reused ids.** If a ticked transaction is deleted elsewhere and a statement is then imported, SQLite may give its id to a new row. The existing delete route has the same limit.
- **Emptied periods.** Deleting the last rows of the newest or oldest month moves the list to the latest month with data (ADR-013's fallback, as today). The message still shows.
- **Browser tests that look for a link named Delete.** The row buttons' labels start with "Delete", so an unscoped `get_by_role("link", name="Delete")` on this page would now match several. Planning could not search the whole test folder. Build should search for it and scope any match to the drawer or use `transaction-delete`; acceptance tests must not be edited.
- **Message in the address.** Reloading shows the toast again, as accepted for T046.

## Decisions

- One transaction is worded in the singular, in the question and in the message: the documents word only the plural question.
- The question passes the posted selection on unchanged, with the list's `total`, and no ids when all matching is set: a recount would hide a change made since the list was shown.
- A stale selection is refused already at the question; an empty one returns with no message: the same outcomes as Apply.
- All matching is guarded by the count only, with no fingerprint of the rows: ADR-013 is binding, and the gap is listed under Risks.
- The dialog's form posts with HTMX and disables its button; the page's form is plain: a double click would otherwise end on "Nothing was changed" after a successful delete.
- On phones the row button sits under the amount, on desktop after the pencil: two 44 px targets on one line would squeeze the description.
- The row button is labelled with the description, and a row delete shows no message: labels stay distinguishable, and the existing delete route is out of scope.
- The `bulk=deleted&n=1` case in `test_bulk_routes.py` is replaced: ADR-013 makes it a valid message.
