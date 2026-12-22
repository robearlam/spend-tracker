# Task Plan — T041: Hide, Hide all and Undo on the Review page

Task: T041
Run: RUN-2026-12-23-T041-PLAN
Date: 2026-12-23

## Goal

On Review, one press hides a single card's transaction, one row of a group, or a whole group, with no confirmation question. A toast says what was hidden, and its **Undo** brings back exactly those transactions.

## Acceptance Criteria

1. A single card has one Hide form (button **Hide**). A group card has one **Hide all** form and one **Hide** form per row. Each posts `csrf_token`, `transaction_ids` (joined with `.`) and `page` to `/review/hide`. None is nested in the save form, and the save forms' actions and fields are unchanged.
2. `POST /review/hide` and `POST /review/hide/undo` are declared before every `/review/{transaction_id}` route. Without a CSRF token they answer 403. Unauthenticated (with a token) they redirect 303 to `/login`.
3. Over HTMX, a hide answers 200 with:
   - the toast, out of band;
   - in place of the submitted card: nothing (single card, Hide all) or the merchant's remaining card (a group left with one is a single card);
   - `HX-Trigger: {"review-changed": {"count": N}}`, so the badges and "To review" follow;
   - when no card is left on the page, the "All caught up" state, or the reload note if other pages still hold cards.
4. Other cards are not re-rendered, so what was typed in them stays.
5. Toast: `Hidden · <description>, <amount>` when one row was hidden, `Hidden · <merchant>, N transactions, <total>` when more were. A refund is negative (`−$15.00`), and the total subtracts refunds. It has an **Undo** form posting `csrf_token` and the hidden ids to `/review/hide/undo`.
6. Undo unhides only those ids. Over HTMX it answers 200 with `HX-Redirect: /review`, otherwise 303 to `/review`.
7. Without HTMX a hide answers 303 to `/review` (page 1) or `/review?page=N`.
8. Already-hidden, unknown and malformed ids are skipped. With none left, hide answers 404. Undo with no hidden id among those sent (including a second press) answers 404.
9. A group save posted after one member was hidden acts only on the visible members.
10. Hide and Undo change only `hidden`: category, note, `reviewed`, flags and rules are as before.
11. The controls work at 390 px with 44 px touch targets and no horizontal scroll, use tokens only, and add no inline script or style.
12. AT-119, AT-120, AT-121, AT-122 and AT-123 are enabled and pass. AT-054 to AT-060 and AT-082 to AT-089 pass unedited.

## Design

### Routes (`web/routes/review.py`)

| Route | Fields | HTMX | Plain | Refusal |
|---|---|---|---|---|
| `POST /review/hide` | `transaction_ids`, `page` | 200 fragment + `HX-Trigger` | 303 to the page | 404 |
| `POST /review/hide/undo` | `transaction_ids` | 200 + `HX-Redirect: /review` | 303 `/review` | 404 |

Parse ids with the existing `_ids` and the page with `_number`. Put both routes beside the group routes, above `/{transaction_id}`.

`review_hide`, in order:
1. `snapshot = review.page_snapshot(session, page_number)` (before hiding).
2. `result = hidden.hide_rows(session, ids)`; `TransactionNotFoundError` gives 404.
3. Not HTMX: redirect to `_page_url(page_number)`.
4. Otherwise reuse `_render_reviewed` with `key=result.key`, `remaining=review.unreviewed_count(session)`, `toast_template="review/_hidden_toast.html"`, `toast={"result": result}`.

`review_hide_undo` calls `hidden.unhide`, maps `TransactionNotFoundError` to 404 and returns `_back_to_review(request)`.

`_render_reviewed`, `_reviewed.html` and `card_changes` need no change. Update the `_reviewed.html` header comment to say a hide uses it too.

### Service and repository

`services/hidden.py`:

```python
@dataclass(frozen=True, slots=True)
class HideResult:
    transaction_ids: tuple[int, ...]  # the ones this call hid, oldest first by (date, id)
    key: str          # merchant_key of the newest hidden row's merchant
    merchant: str     # newest hidden row
    description: str  # newest hidden row's original_description
    total_minor: int  # signed, refunds subtracted

def hide_rows(session: Session, ids: list[int]) -> HideResult   # one commit; TransactionNotFoundError if none
def hide(session: Session, ids: list[int]) -> int               # unchanged signature: len(hide_rows(...).transaction_ids)
def unhide(session: Session, ids: list[int]) -> int             # one commit; TransactionNotFoundError if none
```

- Rename `review._signed` to the public `signed_amount` and use it for `total_minor`.
- Log counts only (`Transactions hidden: %d`, `Transactions unhidden: %d`).

`db/repositories/transactions.py`:
- `hide_transactions` returns the changed rows (`id`, `date`, `original_description`, `merchant`, `amount_minor`, `type`) using `update(...).where(id.in_(chunk), VISIBLE).values(hidden=True).returning(...)`, keeping the chunking. Sort by `(date, id)` in Python. Its only caller is `services/hidden.py`.
- New `unhide_transactions(session, ids) -> int`: chunked update where `HIDDEN`, setting `hidden=False`.

No new read of `transaction`, so the equivalence test needs no new entry. No migration.

### UI

New macro `templates/macros/hide.html`: `hide_form(token, ids, page, target, label, testid, aria_label="", form_class="", button_class="")`, in the style of `macros/dismiss.html`. It renders:

- `<form method="post" action="/review/hide" hx-post="/review/hide" hx-target="closest [data-testid={target}]" hx-swap="outerHTML" hx-disabled-elt="find button[type=submit]">`
- three hidden `<input>`s: `csrf_token`, `transaction_ids` (`ids | join('.')`), `page` (the driver reads inputs inside the form)
- a `<button type="submit" data-testid="{testid}">`, secondary outline: `btn h-11 min-h-11 border-ui-border-strong bg-ui-surface px-5 font-semibold md:h-9 md:min-h-9`

The callers pass `csrf_token()` and `page_number | default(1)`. No `data-edit-form` or `data-swap-errors` on hide forms.

- `review/_card.html`: after the save `</form>`, a Hide form (`ids=[item.id]`, target `review-card`, `testid="review-hide"`, `form_class="flex justify-end"`, `button_class="max-md:w-full"`).
- `review/_group.html`:
  - After the save `</form>`, a Hide all form (`ids=item.transaction_ids`, label `Hide all`, target `review-group`, `testid="review-hide-all"`, same classes).
  - In each `<li>`, wrap the amount and a Hide form (`ids=[row.id]`, target `review-group`, `testid="review-hide"`, `aria_label="Hide <description>, <signed amount>"`, `button_class="px-4 max-md:min-w-11"`) in `<div class="flex shrink-0 items-center justify-between gap-3 md:flex-col md:items-end md:gap-2">`. The `amount` element keeps its test id and classes.
  - Update the comment at the top (the card now has more than one form).
- The save form must stay the first form in each card's markup.
- New `review/_hidden_toast.html`: copy the structure and classes of `_group_toast.html` (`data-toast`, `data-testid="toast"`, check icon).
  - Bold `Hidden`, then ` · `, then one `data-testid="toast-detail"` span.
  - The span reads `description, total|money` when one id, else `merchant, N transactions, total|money`. Keep each phrase on one template line so no space precedes a comma.
  - Undo form: `action` and `hx-post` `/review/hide/undo`, `hx-swap="none"`, inputs `csrf_token` and `transaction_ids`, button `data-toast-undo`.

No JavaScript change: the `review-changed` badge update, toast timer and 404 error toast already apply.

## Approach

A hide answers like a reviewing save (ADR-009 amendment), so the existing snapshot, `card_changes` and `_reviewed.html` do all the in-place work. Hidden rows are already not "open" (`_is_open` includes `VISIBLE`), so the single/group reshaping and stale group saves need no new logic. The new code is two routes, two service functions, one repository function, one macro, one toast and two template edits.

Files: `services/hidden.py`, `services/review.py` (rename only), `db/repositories/transactions.py`, `web/routes/review.py`, `web/templates/macros/hide.html` (new), `web/templates/review/{_card,_group,_hidden_toast,_reviewed}.html`, and the tests below.

## Slices

1. Repository and service: `hide_transactions` returning rows, `unhide_transactions`, `HideResult`, `hide_rows`, `hide`, `unhide`, the `signed_amount` rename; unit tests.
2. The two routes, the macro, the card and group templates, the toast; integration tests.
3. Enable AT-119 to AT-123: delete the five `@pytest.mark.skip` decorators and the then-unused `import pytest` in `tests/acceptance/test_f05_hide_review.py`. Change nothing else there. The driver methods already exist in `tests/support/site.py`.
4. Browser tests; run `factory/validate build`, then `factory/validate all`; check the Review screen and the phone width.

## Test Plan

Unit, `tests/unit/test_hidden_service.py` (existing tests stay unedited):
- `hide_rows`: ids, key, merchant, description and signed total for one purchase, one refund and a mixed group; only the ids actually changed are returned (criteria 5, 8).
- `unhide`: unhides only the given ids, leaves an earlier-hidden row hidden, raises for visible, unknown or empty ids, and changes nothing but `hidden` (6, 8, 10).

Integration, new `tests/integration/test_review_hide_routes.py`:
- Form shape: one hide form on a single card; Hide all plus one per row on a group; fields and ids; `page=2` on page 2; no hide form inside a save form; save form first (1).
- CSRF 403 and unauthenticated redirect for both routes; route order shown by the success cases (2).
- HTMX single hide, row hide (group to single, no `hx-swap-oob` on it) and Hide all: swapped content, `HX-Trigger`, toast text including a refund, other cards absent from the response (3, 4, 5).
- Last card gives the empty state; last card of page 2 gives the reload link (3).
- Plain post redirects, parametrised by page (7).
- 404 for `""`, `abc`, `9999`, an already-hidden id; partly stale Hide all reports and carries only what it hid (5, 8).
- Undo, HTMX and plain; second press 404 (6, 8).
- Stale group save after hiding a member acts on the rest, and the hidden one keeps its note and unreviewed state (9).
- Category, note, `reviewed`, flag rows and rules unchanged by hide then undo (10).
- Logs hold counts only; no `style=` or inline script on the page (11).

`tests/integration/test_review_group_routes.py`: the `<form` count in the success fragment should still be 1 (only the toast). Change only assertions that fail because a group card now holds more than one form.

Browser, `tests/integration/test_review_browser.py`:
- Hide one row of a two-row group, after typing a note on another card: the group becomes a single card, the badge and tab count fall, the typed note remains, the toast shows `Hidden`; press Undo and the group returns; no console errors (3, 4, 5, 6, 11).
- Extend the phone test: Hide, Hide all buttons at least 44 px high and no horizontal scroll (11).
- Row button names begin with `Hide`, so locate Hide all by its full name and row buttons within their `review-group-row`.

Acceptance: AT-119 to AT-123 (criteria 3, 5, 6, 12); AT-054 to AT-060 and AT-082 to AT-089 unedited (1, 12).

## Risks

- The driver and older tests read the first matching form. A hide form placed before the save form could break `tag_attribute(html, "form", ...)` assertions.
- Hidden inputs generated outside a `<form>` element, or a button using the `form` attribute with inputs elsewhere, would not be seen by the driver.
- Two quick presses on two rows of one group: the second response may target a card already replaced. The server state is still right and a reload shows it.
- Undo reloads page 1 and drops unsaved typing, as the existing Undo does.
- Run `factory/validate build` before the browser tests, or new utility classes are missing from the CSS.

## Decisions

Each is in the decision log.

- Hide and Hide all are secondary outline buttons in their own right-aligned row under the save form (full width on phones); row Hide is a small outline button by the amount with a descriptive `aria-label`. There is no mockup, and the save form stays unchanged.
- Toast wording follows the number of rows actually hidden, and Undo carries exactly those ids. The fields do not say which button was pressed.
- The hide update returns the changed rows (`RETURNING`), so no new read is needed and the reported ids cannot drift.
- A group card re-rendered after a row hide shows stored values; unsaved typing on that card only is lost.
- The unused `import pytest` goes with the skip decorators, or lint fails.
