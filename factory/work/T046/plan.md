# Task Plan — T046: Select rows and assign a category in bulk

Task: T046
Run: RUN-2026-12-24-T046-PLAN
Date: 2026-12-24

## Goal <!-- required -->

On the Transactions page the user can tick one row, a whole page, or every transaction matching the timeframe and filters, and give them all a category in one change. The change is all or nothing, teaches no rule, skips repayments and says what it did.

## Acceptance Criteria <!-- required -->

1. The list section sits in `<form id="bulk-form" method="post" action="/transactions/bulk-category">`. Hidden inputs in it: `csrf_token`, `date_from`, `date_to` (first and last day listed, both empty for all time), `q`, `category`, `type` (empty when not filtered), `total` (plain integer), `next` (the current page address, `current_url`).
2. Each row has `<input type="checkbox" name="ids" value="<id>">` with test id `row-select`. One header checkbox, test id `select-all`, works on desktop and phone and ticks or unticks the page.
3. The bar (test id `bulk-bar`) has `bulk-count` (`3 selected`), a select `name="bulk_category"`, **Apply** and **Clear**. With JavaScript it is hidden while nothing is ticked. Without JavaScript it is shown (select and Apply).
4. When every row on the page is ticked and `total` exceeds the rows on the page, `bulk-select-matching` reads `Select all N matching transactions`. Pressing it sets `all_matching`; the count reads `N selected`. Unticking any row drops back to the ticked rows of the page. Clear unticks everything and hides the bar.
5. `POST /transactions/bulk-category` sets `category_id` and `categorised_by = user` on the selected non-repayments not already in that category. Rows already there are untouched but counted as moved. Repayments are untouched and counted as skipped. No rule or alias is created or changed, no other transaction changes, `reviewed` is unchanged, and resolved `uncategorised` flags are cleared. One commit.
6. With `all_matching`, exactly the visible transactions matching the posted dates and filters are covered, resolved on the server, across all pages.
7. Nothing changes, and the refusal message shows, when: an id is unknown, hidden or not a number; a posted date, category, type or `bulk_category` is not usable; or (all matching) the number matching differs from `total`.
8. No ids and no `all_matching`, or no `bulk_category`: nothing changes, 303 to `next` with no message.
9. The answer is a 303 to a same-site `next` (else `/transactions`) with `bulk=moved&n=&skipped=&to=` or `bulk=stale` added. The landing page shows the same timeframe and filters with nothing ticked. None of `bulk`, `n`, `skipped`, `to` appears in any link, form or `next` on it.
10. CSRF (403) and login (redirect) are enforced. About 20,000 matching rows are handled in one request without noticeable delay.
11. Phone width: the checkbox is at least 44 x 44 px and above the card's pencil tap area. Light and dark work, with no CSP errors.
12. `CHANGELOG.md` has an Unreleased "Added" line.

PRD acceptance tests turned on: AT-149, AT-150, AT-151, AT-153, AT-154 (in `tests/acceptance/test_f08_bulk_changes.py`, delete only the `PENDING_CATEGORY` skip decorators). The `PENDING_DELETE` tests stay skipped (T047).

## Design <!-- required -->

### HTTP

`POST /transactions/bulk-category` (in `web/routes/transactions.py`). Form fields, all optional strings: `ids` (repeated, `list[str] | None`), `all_matching`, `date_from`, `date_to`, `q`, `category`, `type`, `total`, `next`, `bulk_category`. FastAPI reads an empty value as missing, so treat `None` and `""` alike. Always 303 on a CSRF-valid, logged-in post.

`GET /transactions` additionally reads `bulk`, `n`, `skipped`, `to`. A notice is built only when: `bulk=stale`; or `bulk=moved` with `n` and `skipped` non-negative integers (bounded digit strings) and `to` the id of an existing category. Anything else is ignored silently. `deleted` is T047's.

Message wording (one element, so the text is contiguous):
- `1 transaction moved to Shopping.` / `2 transactions moved to Shopping.`
- followed, only when `skipped > 0`, by ` 1 repayment skipped.` / ` 2 repayments skipped.`
- stale: `Nothing was changed. The list may have changed since you selected those rows. Select them again.`

### Service (`services/bulk.py`, new)

```python
@dataclass(frozen=True, slots=True)
class BulkSelection:          # the posted text, unparsed
    ids: tuple[str, ...]
    all_matching: bool
    date_from: str
    date_to: str
    search: str
    category: str
    kind: str
    total: str

@dataclass(frozen=True, slots=True)
class BulkResult:
    moved: int
    skipped: int
    category_id: int

def assign_category(session, selection: BulkSelection, category: str) -> BulkResult | None
```

`None` means nothing was selected or no category was chosen. `BulkStaleError(SpendTrackerError)` (new, in `domain/errors.py`, message as above) means refused; nothing has been written.

Resolution, as a private `_resolve(session, selection)` returning `(id, type, category_id)` rows, which T047 reuses:
1. No selection (no ids and not `all_matching`): empty.
2. Validate the posted values in both modes:
   - dates: both empty means all time; otherwise `custom_period(parse_day(date_from), parse_day(date_to))` (from `domain/periods.py`) must not be None;
   - `category`: empty, or digits naming an existing category;
   - `type`: empty, or a `TransactionType` value.
3. `all_matching`: build `TransactionFilters(date_range=(start, end) or None, search=q.strip(), category_id, kind)` and select all matches, with no clamping or fallback. `total` must be digits equal to the number of rows, else stale. Posted ids are ignored.
4. Otherwise: every id must be a digit string of at most 18 characters; dedupe; load the visible rows; the number found must equal the number of distinct ids, else stale.

`assign_category` order: return None if no selection or `category` is empty; check `category` is digits naming an existing category (else stale); resolve; drop repayments (count them); update the ids whose `category_id` differs; call `review.clear_resolved_flags(session)`; `session.commit()`; log counts and the category id only. Do not call `rules.*` or set `reviewed`. Zero rows resolved (all matching with `total=0`): return None.

### Repository (`db/repositories/transactions.py`)

- `matching_rows(session, filters) -> list[tuple[int, str, int]]`: `select(id, type, category_id).where(*_conditions(filters))`.
- `visible_rows(session, ids) -> list[tuple[int, str, int]]`: same columns, `Transaction.id.in_(chunk), VISIBLE`, chunks of `_UPDATE_CHUNK`.
- `set_categories_by_user(session, ids, category_id)`: chunked `update ... where(id.in_(chunk), VISIBLE).values(category_id=..., categorised_by="user")`. Leave the existing `set_categories` (learned rules, includes hidden) as it is.

No schema change.

### UI (`templates/transactions/index.html`, `templates/frame.html`, `static/js/app.js`)

**Form.** Wrap the existing list `<section>` in the form (`flex flex-col gap-4 md:gap-6`). The hidden inputs go inside it. Render the bar only when there are rows. `#list-filters`, `#drawer` and `#dialog` stay outside. `date_from`/`date_to` come from `timeframe.period.start` / `.last`, empty when `period` is none. `csrf_token` uses `csrf_token()`.

**Bar** (above the section, `data-bulk-bar data-testid="bulk-bar"`, surface card as other cards, wraps on phones, `data-total="{{ pager.total }}"` and the total formatted with `"{:,}"` for the wording):
- `<span data-testid="bulk-count" data-bulk-count hidden>`
- `category_select("bulk_category", "New category", listing.categories, none, field_id="bulk-category")`. `CategoryOption` has no colour: add `bulk_choices: list[CategoryChoice]` to `TransactionList`, filled by `category_choices(session)` (also use it to build `categories`; check the order is `sort_order, id`), and pass `bulk_choices` to the macro.
- Apply: `<button type="submit">`, primary. It is the form's first submit button.
- Clear: `<button type="button" data-bulk-clear hidden>`, ghost.
- `<button type="button" data-select-matching data-testid="bulk-select-matching" hidden>`, rendered only when `pager.total > listing.rows|length`.
- T047 adds Delete between Apply and Clear; do not add it.
- Buttons and select are at least 44 px high on phones.

**Table.**
- New first column (`w-10`). The header cell holds `<label>` with `<input type="checkbox" class="checkbox checkbox-sm" data-select-all data-testid="select-all" autocomplete="off" hidden>` and the text `Select all` (`md:sr-only`); hide the label text with the box when there is no JavaScript (a `data-select-all-label` wrapper with `hidden`).
- On phones show the `thead` (`max-md:block`) with only that cell: other `th`s get `max-md:hidden`. Do not add a second header checkbox.
- Row cell: a label of `size-11` on phones wrapping `<input type="checkbox" name="ids" value="{{ row.id }}" data-select-row data-testid="row-select" autocomplete="off" aria-label="Select {{ row.description }}">`. On phones it is `relative z-10` so it sits above the pencil's `after:inset-0` overlay.
- Phone grid becomes `grid-cols-[auto_1fr_auto_auto]`: checkbox `col-start-1 row-span-2`; description and category `col-start-2`; amount `col-start-3`; pencil `col-start-4`.
- Day heading `colspan` 5 becomes 6.

**Notice.** `frame.html`: the toasts div becomes `<div id="toasts" ...>{% block toasts %}{% endblock %}</div>` with no whitespace inside (`empty:hidden` depends on it). `transactions/index.html` fills the block with a `data-toast data-testid="toast"` element: positive-soft for moved (classes as `review/_reviewed_toast.html`), danger-soft for stale (as `showErrorToast`). No Undo.

**`app.js`** (delegated listeners; hooks `[data-bulk-form]` on the form, `[data-select-all]`, `[data-select-row]`, `[data-bulk-bar]`):
- One `syncBulk(form)`: counts ticked rows; header `checked` when all are ticked, `indeterminate` when some are; `bar.hidden` when none; count text `N selected` (`total` label when all matching); Select all matching visible only when all rows are ticked and not already all matching.
- Header change sets every row box and drops `all_matching`. A row change drops `all_matching`.
- Select-matching appends `<input type="hidden" name="all_matching" value="1">` to the form (not rendered by the server); dropping removes it.
- Clear unticks everything, drops `all_matching`, syncs and focuses the header box.
- On load: un-hide the header checkbox, its label, the count and Clear, then sync. Sync again on `pageshow` (back/forward restore).
- On load, also call `watchToast` for every `[data-toast]` already inside `#toasts`, so server-rendered toasts fade.

### Route details

- Keep `current_url` and `Links` as they are; neither includes the message parameters, which satisfies criterion 9.
- Redirect: `destination = _safe_next(next)`; append `("&" if "?" in destination else "?") + urlencode(...)`; `RedirectResponse(status_code=303)`. None result: redirect to `destination` unchanged.
- `BulkStaleError` adds `bulk=stale`. Pass the notice (a small frozen dataclass: kind, count, skipped, category name from `listing.categories`) to the template.

## Approach <!-- required -->

Follow ADR-013: a plain form post plus post/redirect/get, so it works under the CSP and without JavaScript for ticked rows. Selection by posted ids or, for all matching, by the same `_conditions` the list uses, so what is changed is what was listed. JavaScript only manages ticking and bar visibility. No migration, no new dependency, no HTMX on this form.

Files: `services/bulk.py` (new), `services/transactions.py` (`bulk_choices`), `db/repositories/transactions.py`, `domain/errors.py`, `web/routes/transactions.py`, `web/templates/transactions/index.html`, `web/templates/frame.html`, `web/static/js/app.js`, `CHANGELOG.md`, tests. Run `factory/validate build` so new utility classes are compiled.

## Slices <!-- required -->

1. Error, repository functions and `services/bulk.py`, with unit tests.
2. Route, redirect parameters and notice (template block in `frame.html`), with integration tests.
3. Form, hidden inputs, checkboxes, header checkbox and bar markup, including the phone layout. Enable AT-149, AT-150, AT-151.
4. `app.js` selection behaviour and toast fading. Enable AT-153 and AT-154; add browser tests.
5. Hidden equivalence and performance tests, `CHANGELOG.md`, `factory/validate all`, check the Transactions screens at desktop and phone width.

## Test Plan <!-- required -->

**Unit, `tests/unit/test_bulk_service.py`** (`db_session`):
- criterion 5: category and `categorised_by = user` set; already-in-category row untouched but counted; repayment skipped; no learned rule; a second same-merchant unticked row unchanged; `reviewed` unchanged; `uncategorised` flag cleared, other flags kept; choosing Other on an uncategorised Other row keeps its flag.
- criterion 6: all matching across more than 50 rows with a date range, search, category and type; all time; nothing outside is touched; hidden rows excluded.
- criteria 7 and 8, table-driven: unknown, hidden and non-numeric id; one bad date, one empty date, reversed dates; unknown category filter; bad type; bad or unknown `bulk_category`; `total` mismatch; no selection; no category. Each asserts the database is unchanged.

**Integration, `tests/integration/test_bulk_routes.py`:** hidden inputs and checkboxes on the page for month, all time and custom range with filters and page 2 (1, 2); 303 location keeps timeframe and filters and the landing page's links and `next` carry no `bulk`, `n`, `skipped`, `to` (9); message singular and plural, stale, and junk parameters ignored (7, 9); unsafe `next` goes to `/transactions`; 403 without CSRF; redirect when logged out (10); empty list renders no bar.

**Performance** (same file or alongside the existing performance tests): 20,000 rows via `insert_rows`, all matching, one post completes within the bound those tests use (10).

**Equivalence, `tests/integration/test_hidden_equivalence.py`:** after the existing comparisons, run `assign_category` with `all_matching` over all time on both databases with each one's visible count as `total`; results and headline figures must match (ADR-011).

**Browser:** AT-153 and AT-154 (3, 4). Add `tests/integration/test_bulk_browser.py`: unticking after Select all matching returns to 49 selected and submits only ticked rows (4); at phone width, ticking a row does not open the drawer, the box is at least 44 x 44 px and `select-all` works; no console or CSP errors, checked in light and dark (11).

**Acceptance:** AT-149 to AT-151, AT-153, AT-154. All earlier tests pass unedited. In particular `get_by_label("Category").last` in `test_categorisation_browser.py` still resolves to the drawer, which follows the form in the DOM.

## Risks

- The new first column and visible phone `thead` change the Transactions layout; compare screens and run the existing browser tests that click rows.
- A wrapper with a `display` utility must still honour `hidden`; Tailwind's preflight does this, so do not override it.
- SQLite can reuse the id of the newest deleted row after a later import, so a very stale page could tick a different row. This is accepted: single user, and no schema change is in scope.
- A refused change loses the ticks (accepted in ADR-013).

## Decisions

Each is in the decision log.

- Refusal wording: `Nothing was changed. The list may have changed since you selected those rows. Select them again.` No document gives it.
- `total` is compared only with `all_matching`; ticked ids already say which rows are covered.
- Message plurals as above; `0 transactions moved` when only repayments were ticked.
- The form's own action is `/transactions/bulk-category`, so Enter does not post to a route that does not exist.
- Without JavaScript the header checkbox, count, Clear and Select all matching stay hidden.
- One header checkbox for desktop and phone.
- The picker is the `category_select` macro labelled `New category`.
