# Task Plan — T016: Flag uncategorised payments and the Review page

Task: T016
Run: RUN-2026-12-21-T016-PLAN
Date: 2026-12-21

## Goal

After each import, every purchase or refund that no rule could categorise is flagged `Couldn't categorise`. A new Review page (`/review`) lists the flagged, unreviewed transactions as cards with one reason chip per reason. The Review nav item (sidebar, drawer and phone top bar) carries an amber unreviewed-count badge. The import-done page shows a flag card with a Review now button, or a green `Nothing unusual` card.

## Acceptance Criteria

PRD acceptance test turned on: **AT-056** = `test_f05_uncategorised_transaction_is_flagged` in `tests/acceptance/test_f05_anomalies.py`. Delete its skip decorator only.

- [ ] AT-056 passes unchanged: importing `ACME WIDGETS PTY, 45.00` with no matching rule gives exactly one review item whose reasons include `couldn't categorise` (case-insensitive), and `site.review_count() == 1`.
- [ ] `confirm_import` flags, in the same unit of work and the same single commit, each transaction of the new batch that has `categorised_by == "none"` and type `purchase` or `refund`. Repayments, and rows categorised by a starter, learned or user rule, get no flag. An import with no such rows writes no `flag` rows. Reading the batch back uses `import_batch_id` (one query, no per-row queries).
- [ ] `flag` rows are unique per (transaction, reason code). Deleting a transaction, or deleting its import, removes its flags by cascade.
- [ ] `/review` needs login (303 to `/login` when logged out). It lists flagged transactions with `reviewed = false`, newest date first (then newest id), 50 per page with `rel="next"` / `rel="prev"` links. Each card shows description (mono, as printed), merchant, date in the account's date format, type, amount (`money` filter), current category tag, and one chip per reason, worded by `domain/anomalies.py`.
- [ ] Empty state matches `review-empty.png`: `All caught up`, `Nothing needs reviewing. When you import a statement, any unusual or unrecognised payments will show up here.` and a `Back to dashboard` button.
- [ ] The nav Review item shows an amber badge with the unreviewed count on every logged-in page: in the sidebar, in the phone nav drawer and as a Review icon in the 56 px phone top bar. It is hidden at 0 and the link has `aria-label="Review, 4 to review"` (with the real count). The count is the number of distinct flagged transactions with `reviewed = false`, from one query. The badge always equals the number of cards on `/review`.
- [ ] Import-done shows, for the batch just imported, either a warning card `N transaction(s) flagged` with a bullet per reason code present (`2 couldn't be categorised`) and a `Review now` button linking to `/review`, or a green-tick `Nothing unusual` card when the batch has 0 flags.
- [ ] `domain/anomalies.py` defines the four reason codes (`uncategorised`, `unusual_amount`, `new_merchant`, `price_change`) and one function that words a reason from code, params and currency:
  - `Couldn't categorise`
  - `3× your usual Groceries spend`
  - `First payment to this merchant, over $150` (the threshold in the account currency, whole units when it is whole: `€150`, `¥150`)
  - `Recurring payment increased 12%` (or `decreased 8%`)
- [ ] The Review page and badge match `review.png`, `review-empty.png` and `review-phone.png`, and the import-done flag card matches `import-done.png`, at 1440 and 390 px. Touch targets on phone are at least 44 px.
- [ ] Logs carry counts and ids only, never descriptions, merchants or amounts.
- [ ] `factory/validate all` passes.

Out of scope, as the task says: category changes, notes, mark reviewed, Undo toast and the dashboard callout (T017); the amount, new-merchant and price-change checks (T018, T019). The cards here are read-only. The `Reviewed` tab, the rule offer and the note field in the mockups belong to T017.

## Design

### Data model (ADR-004)

Alembic revision `0008_create_flag.py` (down revision `0007`), table `flag`:

| column | type |
|---|---|
| `id` | integer primary key |
| `transaction_id` | integer, FK `transaction.id` ON DELETE CASCADE, not null |
| `code` | String(32), not null (`uncategorised`, `unusual_amount`, `new_merchant`, `price_change`) |
| `params` | JSON, not null (default `{}`) |
| `created_at` | `UtcDateTime`, not null |

Unique constraint on (`transaction_id`, `code`). Its leading column serves the lookup by transaction, so there is no extra index. Add a `Flag` model to `db/models.py`. Generate the revision with autogenerate, then review it by hand. `created_at` uses `sa.DateTime()` like revision 0007. The existing migration-versus-model comparison test must stay green.

Params shapes (JSON ints and strings only, so T018 and T019 only have to write them):

- `uncategorised`: `{}`
- `unusual_amount`: `{"category": "Groceries", "multiple": 3}`
- `new_merchant`: `{"threshold_minor": 15000}`
- `price_change`: `{"change_percent": 12}` (signed: negative means decreased)

### Domain (`domain/anomalies.py`, pure)

```python
class FlagReason(StrEnum):
    UNCATEGORISED = "uncategorised"
    UNUSUAL_AMOUNT = "unusual_amount"
    NEW_MERCHANT = "new_merchant"
    PRICE_CHANGE = "price_change"

def reason_text(code: FlagReason, params: Mapping[str, int | str], currency: Currency) -> str
def reason_summary(code: FlagReason, count: int) -> str   # import-done bullets
```

`reason_summary` wording: `N couldn't be categorised`, `N are much higher than usual for their category`, `N first payments to a merchant, over the usual limit`, `N recurring payment(s) changed in price`. Pick the plural forms so "1" reads correctly, e.g. `1 recurring payment went up in price` (`went down` for a negative change only if T019 needs it; here count only, so use `changed in price`).

For `new_merchant` the amount is formatted with `format_money` and `.removesuffix(".00")` when the currency has 2 decimals. A zero-decimal currency is already whole.

### Services (`services/review.py`; no fastapi, no web imports, does not import `services/imports.py`)

- `flag_batch(session, batch_id) -> int`: the plain function over a batch id that T018 and T019 extend. It selects the ids of the batch's transactions with `categorised_by == "none"` and `type in (purchase, refund)`, then bulk-inserts `Flag` rows (`code="uncategorised"`, `params={}`, `created_at` passed in from the clock). It does not commit and returns the number flagged. Signature: `flag_batch(session, clock, batch_id)`.
- `unreviewed_count(session) -> int`: `select count(distinct flag.transaction_id)` joined to `transaction` where `reviewed` is false.
- `review_items(session, currency, page) -> ReviewPage`: one query for the page's transactions joined to `category` (ordered date desc, id desc, limit and offset), one query for `flag` rows `in_` those ids, grouped in Python. It returns frozen dataclasses (`ReviewItem`: id, description, merchant, date, amount_minor, type, category name and colour index, `reasons: tuple[str, ...]` already worded; `ReviewPage`: items, `Pagination` from `services/paging.py`, total).
- `batch_flag_summary(session, batch_id) -> FlagSummary`: `total` (distinct flagged transactions in the batch) and `lines: tuple[str, ...]` (one `reason_summary` per code present, in the order uncategorised, unusual_amount, new_merchant, price_change). Counts come from one grouped query.

Aggregates and the join are SQL (`select`, `func`). Put the queries in `db/repositories/flags.py` (non-trivial queries belong in `db/repositories/`).

### HTTP

| Route | Behaviour |
|---|---|
| `GET /review` | Full page `review/index.html`. Query `page=<n>`. Login required by the app-wide gate; no new public path. |
| `GET /import/done/{batch_id}` | Existing route; also passes `flags = review.batch_flag_summary(...)` to `imports/done.html`. |

No POST routes are added (so no CSRF surface). Router `web/routes/review.py`, registered in `app.py` with `app.include_router(review.router)`.

### UI

Mockups: `review.png`, `review-empty.png`, `review-phone.png`, `import-done.png`. Content width 960 px (the existing `max-w-240` wrapper used by the import pages). Tokens and daisyUI only; no hex values, no `style=`, no inline scripts.

- **Page header**: `Review`, with subtitle `These payments looked unusual. Confirm the category, add a note if it helps, and mark each one reviewed.` Under it, the tab strip shows only the active `To review N` tab (count pill). The `Reviewed` tab is T017's.
- **Card** (`review/_card.html`, named as a partial so T017 can swap it with HTMX): description in `font-mono` uppercase as printed (`data-testid="description"`), amount at the right (`data-testid="amount"`, tabular), second line `<time datetime="YYYY-MM-DD">` in the account's format, a `·` and the type tag. Below it a row of reason chips, then the current category tag (`category_tag` macro). The card element carries `data-testid="review-card"` and `data-id="<transaction id>"`; it also has `data-testid="merchant"` text (muted) and a `data-testid="kind"` tag via `tx_type_tag`.
- **Reason chip** macro `reason_chip(text, code)` in `macros/tags.html`: amber-soft pill (`bg-ui-warning-soft text-ui-warning`), small icon per code (`alert-circle` for uncategorised; add `trend-up`, `plus` and `repeat` icons to `macros/icons.html` for the other three, since T018 and T019 render them), `data-testid="review-reason"`. Colour is not the only signal: the chip carries the text.
- **Empty state**: `empty_state` macro with a green-tick variant. Add an optional `tone` parameter, or reuse it as is, with title `All caught up`.
- **Phone**: cards stack full width, with at least 44 px for the buttons and links. Page padding and gaps come from the shared frame.
- **Pagination**: previous and next links (`rel="prev"`, `rel="next"`) below the cards when `page_count > 1`, as on the Transactions page.
- **Nav badge** (`macros/nav.html`): `nav(active, labels, selected_month, review_count=0)` renders, for the Review item only and only when `review_count > 0`, `<span data-testid="review-count" class="ml-auto ... bg-ui-warning text-white ...">{{ review_count }}</span>` (the allowed white-on-amber exception) and `aria-label="Review, N to review"` on the link. Below `lg` (icon-only sidebar) the badge sits as a small pill over the icon corner. `frame.html` sets `review_total = unreviewed_count()` once and passes it to both `nav(...)` calls and to the phone top bar, which gains a Review link (44 px, flag icon, same badge) between the brand and the menu button.
- **Import-done** (`imports/done.html`): the second section becomes a two-column grid on `md` and up (flag card, then the existing spend card), one column on phone, as in `import-done.png`. Flag card: warning-soft panel, heading `N transaction(s) flagged` in the warning colour (the task's wording wins over the mockup's `N to review`), `These payments looked unusual:`, a bullet per `flags.lines`, a primary `Review now` button to `/review`. No flags: a card with a green check, `Nothing unusual`, one muted sentence. The mockup's `Categorised automatically 49 of 51` row is not in scope.

## Approach

Smallest change that fits ADR-002: the flag step is a plain function in `services/review.py`, called from `confirm_import` after the bulk insert and before the one `session.commit()`. `confirm_import` already holds `batch.id`; it only gains the line `flagged = review.flag_batch(session, clock, batch.id)` and the count in its log message. T018 and T019 later add their checks inside `flag_batch` and never touch `confirm_import` again. `services/review.py` imports only `db` and `domain`, so there is no cycle with `services/imports.py`.

The badge count is needed on every page. A Jinja global `unreviewed_count` is added to `web/templating.py` as a `@pass_context` function, like `signed_in_username`. It opens a session from `request.app.state.session_factory`, calls `review.unreviewed_count`, and caches the result on `request.scope["state"]` so a page that renders the frame twice does one query. `web/` keeps no db imports (it goes through the service). Routes that already hold a `SessionDep` need no change.

Files affected:

- new: `src/spend_tracker/domain/anomalies.py`, `src/spend_tracker/services/review.py`, `src/spend_tracker/db/repositories/flags.py`, `src/spend_tracker/db/migrations/versions/0008_create_flag.py`, `src/spend_tracker/web/routes/review.py`, `src/spend_tracker/web/templates/review/index.html`, `review/_card.html`
- changed: `db/models.py`, `services/imports.py` (one call and the log line), `web/app.py` wiring in `src/spend_tracker/app.py`, `web/templating.py`, `web/routes/imports.py` (done page context), `web/templates/frame.html`, `macros/nav.html`, `macros/tags.html`, `macros/icons.html`, `imports/done.html`
- tests: `tests/acceptance/test_f05_anomalies.py` (delete one decorator), `tests/support/site.py`, `tests/screens/test_screens.py`, new unit and integration tests (see Test Plan)

Layer check: `domain/anomalies.py` has no I/O and imports only `domain.currencies` and `domain.money`; no `lint-imports` change is needed.

## Slices

1. **Domain wording.** `domain/anomalies.py` with `FlagReason`, `reason_text`, `reason_summary`, and its parametrised unit tests.
2. **Storage.** `Flag` model, migration `0008`, a migration test case (table exists, cascade works with foreign keys on).
3. **Flagging service.** `db/repositories/flags.py` and `services/review.py` (`flag_batch`, `unreviewed_count`, `review_items`, `batch_flag_summary`), the one-line call in `confirm_import`, and unit tests.
4. **Count in the frame.** `unreviewed_count` Jinja global, nav badge, phone top bar link, icons; integration test of the badge on a normal page.
5. **Review page.** Route, `review/index.html`, `_card.html`, `reason_chip`, empty state, pagination; integration tests.
6. **Import-done.** Flag summary in the route and the flag / `Nothing unusual` cards.
7. **Driver and acceptance.** Implement `Site.review_items()` and `Site.review_count()`, delete the AT-056 skip decorator.
8. **Screens.** Add `review`, `review-empty`, `review-phone` to `DELIVERED` in `tests/screens/test_screens.py` (remove them from `PENDING`); `review-empty` uses `NEEDS_LOGIN`; `review` and `review-phone` seed the design dataset plus `ACME WIDGETS PTY` (2026-11-19, 45.00) and other uncategorised rows, then open `/review`. Check the `import-done` shot now shows the flag card.
9. **Validate.** `factory/validate all`; compare `factory/screens/*.png` with the mockups.

## Test Plan

| Criterion | Test |
|---|---|
| AT-056 | `tests/acceptance/test_f05_anomalies.py::test_f05_uncategorised_transaction_is_flagged`, skip decorator removed, nothing else changed. Uses the real routes through the driver. |
| Reason wording | `tests/unit/test_anomalies.py`, parametrised: all four codes; `$150` for AUD, `€150` for EUR, `¥150` for JPY; whole-number percent (`12%`); `increased` for a positive and `decreased` for a negative change; multiple `3×`; `reason_summary` singular and plural. |
| Flagging rules | `tests/unit/test_review_service.py` (in-memory `db_session`, shared fakes): uncategorised purchase and refund are flagged; repayment is not; starter-, learned- and user-categorised rows are not; an import with no uncategorised rows writes 0 `flag` rows; a second batch only flags its own rows; running `flag_batch` twice on a batch does not duplicate (unique constraint respected, or the second call is guarded). |
| One unit of work | Unit test: `flag_batch` does not commit (a rollback after it leaves no flags); `confirm_import` leaves flags and transactions together. |
| Count and list | Unit tests for `unreviewed_count` (ignores `reviewed = true` rows, counts a transaction with two flags once) and `review_items` (newest first, reasons worded, pagination at 50). |
| `/review` needs login | `tests/integration/test_review_routes.py`: logged-out GET returns 303 to `/login`. |
| Badge matches the list | Integration: import three uncategorised rows; `/review` has 3 `review-card` elements and the nav `review-count` reads `3`, with `aria-label="Review, 3 to review"`; with nothing flagged the badge is absent. |
| Cascade | Integration: delete the import through the history route; `/review` is empty and the badge is gone. Also delete one transaction and check its card leaves. |
| Empty after reviewed | Integration: mark rows `reviewed = true` by the builder path available (a direct session update in the test through `db_session` is acceptable for this setup only, no internal interface is stubbed); `/review` shows `All caught up`. T017 will add the real action. |
| Import-done card | Integration on `/import/done/{id}`: the flag card with `N transaction(s) flagged`, bullet text and a `Review now` link to `/review`; and `Nothing unusual` when the batch is fully categorised. |
| Migration | Existing Alembic upgrade-and-compare test passes; a new case checks `flag` cascades. |
| Screens | `factory/validate screens` renders `review`, `review-empty`, `review-phone` and `import-done` (flag card); QA compares them with the mockups. |
| Logging | Unit test with `caplog`: the flag log line contains counts and no description text. |
| CSP / no inline | The existing CSP and `style=` checks over rendered pages cover the new templates; `/review` is added to the pages they walk if they list pages explicitly. |

## Risks

- A bulk first import of past statements can leave hundreds of uncategorised flags. Pagination at 50 keeps the page light, and the count query stays one indexed aggregate.
- The count runs on every page render (one query). It joins `flag` to `transaction` on the primary key; with the unique constraint's index this is cheap at about 20,000 rows. If it ever shows in profiling, add `ix_transaction_reviewed`.
- `confirm_import` is called from several tests and the screen seeding. The extra call adds a flag insert inside the same commit; no existing assertion counts tables, but run the whole unit suite to be sure.
- The mockup's review card has controls (category select, note, Mark reviewed, rule offer, toast) that this task must not build. The card partial is laid out so T017 can add the form below the chips without moving the testids.
- A transaction edited later to type `repayment` keeps its flag and still shows on `/review`. Repayments are only excluded at flag time here; T017 (which handles edits and marking reviewed) should clear or filter such flags.
- Heading conflict on import-done (`N transactions flagged` in the task versus `N to review` in the mockup): resolved in favour of the task text; see Decisions.

## Decisions

1. Flag step signature is `flag_batch(session, clock, batch_id)`, a plain function that does not commit and is called by `confirm_import` before its single commit — keeps one unit of work and lets T018 and T019 extend it without editing `confirm_import`.
2. Reason params are stored as signed or plain ints and strings (`multiple`, `category`, `threshold_minor`, `change_percent`) and worded at read time from the account currency — the wording follows the currency setting even after a change, and T018 and T019 only write numbers.
3. `new_merchant` wording shows the threshold (`over $150`), not the transaction's amount — matches the PRD (`First payment to this merchant, over $150`).
4. The review list is paginated at 50 with `rel="next"`/`rel="prev"` links, reusing `services/paging.py` — a first bulk import can flag hundreds of rows; the driver follows `next` as `Site.transactions` does.
5. The Review page shows only the `To review N` tab; the `Reviewed` tab and its count are left to T017 — nothing in this task can mark a transaction reviewed, so that list would always be empty.
6. Import-done flag card heading uses the task's wording (`N transactions flagged`) with the mockup's layout and bullets — the task text is the explicit contract; the mockup differs only in the heading words.
7. The nav count is exposed to templates as a `@pass_context` Jinja global (`unreviewed_count`) cached per request, not added to every route's context — every logged-in page needs it, and this keeps routes and the `web` layer free of db access.
8. Count is `count(distinct transaction_id)` of flags on unreviewed transactions — a transaction with two reasons is one item to review, so the badge equals the number of cards.
9. The mockup row `Categorised automatically 49 of 51` on import-done is not built — it is outside this task's scope (flag card or `Nothing unusual` only).
10. Repositories for the flag queries live in `db/repositories/flags.py` — the coding standard puts non-trivial and aggregate queries there.
