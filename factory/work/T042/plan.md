# Task Plan — T042: Show hidden and Unhide

Task: T042
Run: RUN-2026-12-23-T042-PLAN
Date: 2026-12-23

## Goal

From the transactions list, the user can open a view of every hidden transaction, from all months, and bring any one back with a single press. An unhidden transaction counts everywhere again, with the category and note it has, and returns to Review only if it was unreviewed and still has a reason.

## Acceptance Criteria

1. `GET /transactions` shows a link with the exact text `Show hidden` and `href="/transactions/hidden"` in every state: with data (none, some or no hidden rows), with filters that match nothing, in a month with no rows, and on the `No transactions yet` state (everything hidden or nothing imported).
2. `GET /transactions/hidden` (200 when logged in) lists only hidden transactions, from every month, ordered by date descending then id descending, 50 per page (`TRANSACTIONS_PAGE_SIZE`). The next page link has `rel="next"`, the previous `rel="prev"`. A missing, non-numeric or out-of-range `page` is clamped. The list's `month`, `q`, `category` and `type` parameters have no effect.
3. Each row is `data-testid="hidden-row"` with `data-id`, and holds `data-testid="description"` (as printed), `<time datetime="YYYY-MM-DD">` showing the date in the account's date format, `data-testid="category"`, `data-testid="amount"` (refund negative with the real minus sign; purchase and repayment unsigned) and a form `method="post" action="/transactions/{id}/unhide"` with `csrf_token` and `page`.
4. With nothing hidden the view shows `No hidden transactions` and no rows.
5. `POST /transactions/{id}/unhide` answers 303 to `/transactions/hidden` (`?page=N` when N > 1). The form has no `hx-*` attribute, so it works without JavaScript and needs one press.
6. After unhiding, the transaction is back in the list, totals and export with its category and note. It is on Review only if it is unreviewed and still has a flag. No check, sweep or rule runs on unhide.
7. Unhide answers 404 for an unknown or visible id and changes nothing; 403 without a CSRF token; an unauthenticated `GET` or `POST` redirects to login.
8. At 390 px the view has no horizontal scrolling, rows are cards, Unhide is at least 44 x 44 px, and `Back to transactions` (to `/transactions`) is available at every width.
9. `README.md` and `CHANGELOG.md` describe hiding, Show hidden and Unhide.
10. AT-124 to AT-128 pass with only their `skip` decorators removed.

Acceptance tests turned on, all in `tests/acceptance/test_f06_hidden_view.py`:

| ID | Test (file order) |
|---|---|
| AT-124 | `test_f06_show_hidden_lists_it_and_unhide_brings_it_back` |
| AT-125 | `test_f06_an_unhidden_reviewed_transaction_stays_off_review` |
| AT-126 | `test_f06_show_hidden_lists_every_month_newest_first` |
| AT-127 | `test_f06_show_hidden_with_none_hidden` |
| AT-128 | `test_f06_categories_and_renames_apply_to_hidden_transactions` |

## Design

### HTTP routes

| Route | Behaviour |
|---|---|
| `GET /transactions/hidden?page=N` | Renders `transactions/hidden.html`, `active="transactions"`. |
| `POST /transactions/{transaction_id:int}/unhide` | Form field `page` (optional). Calls `hidden.unhide(session, [transaction_id])`; `TransactionNotFoundError` becomes 404; else 303 to the hidden view. |

Both are protected and CSRF-checked by default (do not add them to `PUBLIC_PATHS`). No existing route or form changes. No migration.

### Data access and service

- `db/repositories/transactions.py`: move the select and record building of `list_page` into a private `_records(session, conditions, limit, offset) -> list[TransactionRecord]`, keeping the join and the `(date desc, id desc)` order. `list_page` calls it with `_conditions(filters)`. Add `hidden_page(session, limit, offset)` (calls it with `[HIDDEN]`) and `count_hidden(session) -> int` (`where(HIDDEN)`). Use the `HIDDEN` predicate only; never spell the condition. These are not visible-only reads, so the equivalence test does not change.
- `services/hidden.py`:

```python
@dataclass(frozen=True, slots=True)
class HiddenTransaction:
    id: int
    date: dt.date
    description: str  # as printed on the statement
    amount_minor: int
    type: str
    category_name: str
    colour_index: int


@dataclass(frozen=True, slots=True)
class HiddenList:
    rows: list[HiddenTransaction]
    pagination: Pagination


def list_hidden(session: Session, page: int) -> HiddenList: ...
```

`list_hidden` follows `list_transactions`: count, `page_count = max(1, ceil(total / TRANSACTIONS_PAGE_SIZE))`, `build_pagination`, then the offset query. No commit.

### UI (no mockup; reuse the transactions list's table and phone cards)

**List header** (`transactions/index.html`): group the `h1` with a ghost link `Show hidden` (accent text, underline on hover, focus ring, `min-h-11 md:min-h-0`, `inline-flex items-center`) to its right. The month picker stays on the right on desktop and below on phones. The link is outside the `has_any_transactions` condition.

**Hidden view** (`transactions/hidden.html`, extends `frame.html`, title and `h1` `Hidden transactions`):

- Muted subtitle: `Left out of lists, totals and checks until you unhide them.`
- Ghost link `Back to transactions` to `/transactions`, in the header.
- Empty: a card with `empty_state("list", "No hidden transactions", "Transactions you hide are listed here.", "Back to transactions", "/transactions")`.
- Otherwise the same section, table and row classes as the list. Columns: Date, Description, Category, Amount, and an `sr-only` heading for the action. No month picker, filters, summary line or edit link.
- Description in `font-mono` with `break-words`; `refund_tag()` or `repayment_tag()` beside it as on the list. Refund amount uses `text-ui-positive`; a repayment row is `text-ui-subtle`.
- Category: `category_tag(name, colour_index, true)`; for a repayment `<span data-testid="category">—</span>`.
- Unhide: secondary button (same classes as the button in `macros/hide.html`: `h-11 min-h-11 md:h-9 md:min-h-9`), text `Unhide`, `aria-label="Unhide {description}"`.
- Phone (`max-md`): each row is a card grid: description and amount on the first line, date (muted) and category on the second, Unhide full width on the third. The date cell stays visible (no day headings). Keep a single `<time>` per row.
- Below the table: the `N–M of T` range and page links, as on the list.

**Pagination macro:** move the list's `<nav aria-label="Pages">` block into `templates/macros/pagination.html` as `page_nav(pager, href)` (`href` is called with a page number) and use it from both pages. The list passes `links.page`. The route module gets `_hidden_url(page: int) -> str`, returning `/transactions/hidden` for page 1 and `/transactions/hidden?page=N` otherwise; the view passes it to the template as `page_url`, and the unhide redirect uses it too. Markup, `rel` attributes and `data-testid="range"` stay unchanged.

### Documentation

- `README.md`: new short section `## Hiding transactions` after "Supported statements": hide from Review (with Undo) or the edit drawer; hidden ones are counted nowhere and left out of the CSV export; importing the statement again does not bring them back; **Show hidden** on Transactions lists them with **Unhide**; Delete is different (permanent, and re-importing restores it). Fictional examples only.
- `CHANGELOG.md`: rewrite the existing "Hide a transaction from the edit drawer" bullet to also cover Hide on Review with Undo, and Show hidden with Unhide.

## Approach

The hidden state, the exclusion predicate and `hidden.unhide` (which changes only `hidden`, commits once and raises for unknown or visible ids) already exist from T040 and T041. This task adds one paged read, two routes, one template and a link. Flags stay on hidden rows and Review reads only visible ones, so criterion 6 needs no new logic.

Files:

- `src/spend_tracker/db/repositories/transactions.py`
- `src/spend_tracker/services/hidden.py`
- `src/spend_tracker/web/routes/transactions.py` (next to the hide route)
- `src/spend_tracker/web/templates/transactions/index.html`, `transactions/hidden.html` (new), `macros/pagination.html` (new)
- `README.md`, `CHANGELOG.md`
- tests listed below

`tests/support/site.py` already has `hidden_transactions` and `unhide`; no change is needed there.

## Slices

1. Repository `_records`, `hidden_page`, `count_hidden`; `services/hidden.list_hidden`; unit tests.
2. Pagination macro, with the list using it (existing list tests stay green).
3. `GET /transactions/hidden`, the template and the `Show hidden` link; integration tests.
4. `POST /transactions/{id}/unhide`; integration tests; remove the five `skip` decorators (and the then unused `PENDING` constant and `pytest` import, so lint passes; assertions untouched).
5. Phone browser test, `README.md`, `CHANGELOG.md`; run `factory/validate build`, then `factory/validate all`.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | AT-124, AT-126; integration: link present with nothing imported, with none hidden, with a filter matching nothing and in an empty month |
| 2 | AT-126; unit (`tests/unit/test_hidden_service.py`): only hidden rows, `(date, id)` order with a same-date tie, 51 rows give two pages, page clamped, empty; integration: `rel="next"`, list filter parameters ignored |
| 3 | AT-124, AT-126; integration: refund and repayment rows (sign, tag, dash), form fields, `<time>` in the account's date format (one non-default format) |
| 4 | AT-127 |
| 5 | AT-124; integration: 303 location for page 1 and page 2, unhiding the only row on the last page lands on the earlier one, no `hx-` attribute on the form |
| 6 | AT-124, AT-125, AT-128; integration: an uncategorised row hidden, then categorised by a learned rule, is not on Review after unhide; existing `test_unhiding_changes_only_hidden_and_only_the_given_ids` |
| 7 | integration (`tests/integration/test_hidden_view_routes.py`, new): unknown id and visible id 404, no token 403, unauthenticated GET and POST redirect to login |
| 8 | browser test in `tests/integration/test_transactions_browser.py` at 390 px: open the view from the link, no horizontal overflow, Unhide box at least 44 px, press it and see the empty state, no console errors |
| 9 | review of the two files; `lint` (repo hygiene) |
| 10 | `factory/validate test` |

Also add `/transactions/hidden` to `PAGES` in `tests/integration/test_cache_headers.py`. No screens test: there is no mockup.

## Risks

- The pagination macro touches the list; keep the markup identical so the driver's `rel="next"` following and `range` test id still work.
- The acceptance driver reads `category` and `amount` as the first matching test id inside the row, so render each once per row (do not duplicate elements for desktop and phone).
- The site driver finds the Unhide form by exact `action="/transactions/{id}/unhide"`; do not add a query string to it.

## Decisions

- The `Show hidden` link sits beside the page title, outside every list state: present in all of them without changing the filter row.
- The Unhide form sends `page`, and the redirect returns to that page (clamped): the user keeps their place.
- Phone cards show the full date and have no day headings: rows span months and years, and the day heading omits the year.
- A hidden repayment shows a dash as category plus the Repayment tag; refunds keep the minus sign and tag; no note, Edited marker or edit control: matches the list, and the PRD names only date, description, category and amount.
