# Task Plan — T040: Hidden transactions are counted nowhere, with Hide in the edit drawer

Task: T040
Run: RUN-2026-12-23-T040-PLAN
Date: 2026-12-23

## Goal

The user presses **Hide** in the edit drawer (or on the no-JavaScript edit page) and the transaction is treated as if it did not exist: it leaves the list, totals, charts, insights, budgets, Review, later checks, the import-done spend and the CSV. It still counts for duplicate detection, stays in its import, and follows category, merchant and rule changes (PRD 004, ADR-011).

## Acceptance Criteria

1. Revision `0011` adds `transaction.hidden` (`Boolean NOT NULL`, server default false). Rows present before the upgrade are not hidden. `upgrade head` shows no difference from the models.
2. `db/repositories/visibility.py` defines `VISIBLE` and `HIDDEN`, and no other module spells the condition.
3. Every read in ADR-011's "Visible only" table applies `VISIBLE`, subqueries included. Every "Hidden rows included" query is unchanged.
4. An equivalence test (same data, rows hidden versus deleted) gives equal results for every visible-only read: list and summary, dashboard, insights, budgets and suggestions, Review and unreviewed count, Settings count and date range, import-done, CSV, and the flags of a later import.
5. A hidden row still: is listed as a duplicate on re-import; counts in the delete-import question and is deleted with its import; counts in category and merchant-rename questions; moves with a category delete, a merchant rename and a learned rule; counts in rule match counts; has its resolved "couldn't categorise" flag swept. Saved `imported` and `duplicates` counts never change.
6. The drawer and the edit page have a **Hide** button that posts only `csrf_token` and `next` to `POST /transactions/{id}/hide`. No confirmation and no toast. It answers 303 to the same place Delete would (unsafe `next` becomes `/transactions`). It works without JavaScript and discards unsaved typing.
7. Hiding changes only `hidden`: category, note, `reviewed`, rules and flags are unchanged, and no check or sweep runs.
8. A hidden transaction's edit (GET and POST), revert, delete (GET and POST), `POST /review/{id}` and `POST /review/{id}/undo` answer 404; so do the group save and group undo when every id is hidden. Hiding an unknown or already hidden id answers 404. Missing CSRF answers 403; a logged-out request is redirected to login.
9. The import-done page renders when every row of its import is hidden. With everything hidden, the dashboard, list and insights show their existing no-data states.
10. Existing 20,000-row and other performance tests pass. The footer uses tokens only and all four buttons fit at 390 px.
11. `CHANGELOG.md` has an Unreleased entry. AT-109 to AT-118 are enabled and pass; earlier acceptance tests pass unedited.

PRD acceptance tests turned on, all in `tests/acceptance/test_f06_hidden_not_counted.py` (delete the `skip` decorators only, in file order):

| AT | Test |
|---|---|
| AT-109 | `test_f08_hide_from_the_edit_drawer_takes_it_off_the_list` |
| AT-110 | `test_f06_the_list_and_dashboard_leave_a_hidden_transaction_out` |
| AT-111 | `test_f06_importing_again_lists_a_hidden_transaction_as_a_duplicate` |
| AT-112 | `test_f06_the_dashboard_opens_on_the_latest_month_with_a_visible_transaction` |
| AT-113 | `test_f06_a_hidden_recurring_payment_leaves_insights` |
| AT-114 | `test_f06_the_csv_export_leaves_a_hidden_transaction_out` |
| AT-115 | `test_f06_a_hidden_transaction_stays_hidden_after_a_restart` |
| AT-116 | `test_f06_a_hidden_transaction_stays_part_of_its_import` |
| AT-117 | `test_f05_later_checks_ignore_hidden_transactions` |
| AT-118 | `test_f07_budgets_ignore_hidden_transactions` |

If `PENDING` is then unused, leave the constant: ruff does not flag it, and T040 must not edit anything but the decorators.

## Design

### Data model

- `Transaction.hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())`. No new index.
- `db/migrations/versions/0011_add_transaction_hidden.py`, hand-written, `down_revision = "0010"`: `op.add_column("transaction", sa.Column("hidden", sa.Boolean(), nullable=False, server_default=sa.false()))`; downgrade drops the column.

### Query predicate

```python
# db/repositories/visibility.py
VISIBLE: ColumnElement[bool] = Transaction.hidden.is_(False)
HIDDEN: ColumnElement[bool] = Transaction.hidden.is_(True)
```

`HIDDEN` has no caller until T042.

### Where `VISIBLE` goes

| Module | Change |
|---|---|
| `repositories/transactions.py` | `month_range`; `_conditions` (start the list with `VISIBLE`, which covers `list_page` and `count_and_spend`); `get_transaction` (replace `session.get` with `session.scalars(select(Transaction).where(Transaction.id == id, VISIBLE)).first()`); `newest_editable_id`; `spend_by_month_for_batch`; `repayments_for_batch`; `export_records` |
| `repositories/reports.py` | `spend_by_month_and_category`, `top_merchants`, `month_counts` |
| `repositories/insights.py` | `merchant_spend_by_month`, `month_spending`, `recurring_candidate_charges` (outer **and** `billed_in_month`), `first_purchase_dates` (outer **and** `billed_in_month`), `months_with_data_until`, `fee_candidates` |
| `repositories/flags.py` | `uncategorised_ids`; `earliest_transaction_date`; `batch_purchases`; `category_purchase_history`; `first_positions` (all three selects: `merchants`, `first_day`, outer); `merchant_purchase_history` (both selects); `_is_open` (now returns three conditions; update its annotation); `unreview`; `unreviewed_count`; `flagged_transaction`; `batch_code_counts`; `batch_flagged_total` |
| `services/settings.py` | `.where(VISIBLE)` on the count/min/max select in `get_settings` |
| `services/review.py` | `undo_reviewed` uses `queries.transactions.get_transaction` instead of `session.get` |

Unchanged: `original_row_counts`, `count_for_batch`, the import delete cascade, `category_counts`, `move_category`, `recategorise_candidates`, `set_categories`, `merchants.count_transactions`, `merchants.rename_transactions`, `rules.match_inputs`, `clear_resolved_uncategorised`, and the flag-table statements `flagged_pairs`, `flags_for`, `add_flags`, `keep_uncategorised`, `delete_for_transaction`.

### Service

`services/hidden.py`:

```python
def hide(session: Session, ids: list[int]) -> int:
    """Hide those of ``ids`` that are visible; how many. TransactionNotFoundError when none is."""
```

It calls a repository function in `repositories/transactions.py` (for example `hide_transactions(session, ids) -> int`: `update(Transaction).where(Transaction.id.in_(ids), VISIBLE).values(hidden=True)`, chunked by `_UPDATE_CHUNK`, returning the summed rowcount). Zero raises without committing; otherwise one commit and a log line with the count only. No review checks, sweep, or rule calls. Unhide and the hidden list are T042.

### Route

`POST /transactions/{transaction_id:int}/hide` in `web/routes/transactions.py`, next to the delete routes. Form field `next` (alias, default empty); CSRF comes from the middleware. Calls `hidden.hide(session, [transaction_id])`, maps `TransactionNotFoundError` to 404, returns `_leave(request, _safe_next(next_url))`.

### UI (`transactions/_edit_form.html`, shared by drawer and page)

- After the edit form's closing `</form>` (never nested inside it):

  ```html
  <form id="hide-form" method="post" action="/transactions/{{ view.id }}/hide" class="hidden">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <input type="hidden" name="next" value="{{ next_url }}">
  </form>
  ```

  No `hx-*` attributes. It must follow the edit form, because the driver reads the first `csrf_token` and `next` on the page from the edit form.
- In the footer: `<button type="submit" form="hide-form" data-testid="transaction-hide">Hide</button>`, right after the Delete link. Classes: `btn mr-auto h-11 min-h-11 border-ui-border-strong bg-ui-surface px-4 font-semibold md:h-10 md:min-h-10 md:px-5`.
- Move `mr-auto` from Delete to Hide, giving Delete, Hide on the left and Cancel, Save on the right.
- Footer container: `gap-2 md:gap-3`, `px-4 md:px-6`, add `flex-wrap`. All four buttons use `px-4 md:px-5`.
- No script change. The sr-only default submit button stays first, so Enter still saves.

## Approach

One shared predicate added explicitly to each listed query (ADR-011), a small use case, one route and one button. No layer changes and no new dependency. The empty states need no new code: `month_range` returns `None` when everything is hidden, so the dashboard, list and insights take their existing no-data paths, and `imports/done.html` already renders an empty month list. Build confirms this with tests and fixes a template only if a test fails.

Files: `db/models.py`, the new migration, `db/repositories/{visibility,transactions,reports,insights,flags}.py`, `services/{hidden,settings,review}.py`, `web/routes/transactions.py`, `web/templates/transactions/_edit_form.html`, `CHANGELOG.md`, tests.

## Slices

1. Column and migration `0011`, model, migration and upgrade tests.
2. `visibility.py` and `VISIBLE` in every query in the table above (and `undo_reviewed`). The existing suite stays green, since nothing is hidden yet.
3. `services/hidden.py` with its repository update; unit tests for hide, the 404 cases and "included" behaviour; the equivalence test.
4. Route, the hide form and footer button; route and browser tests.
5. Enable AT-109 to AT-118; add the `CHANGELOG.md` line under `### Added` ("Hide a transaction from the edit drawer: it is left out of lists, totals, checks and exports, and importing its statement again does not bring it back."). Run `factory/validate all`.

## Test Plan

| Criteria | Tests |
|---|---|
| 1 | `test_migrations.py`: `upgrade_head` matches the models (existing); `hidden` is not nullable. `test_upgrade.py`: a database at `0010` with a row upgrades and that row has `hidden = 0`. |
| 2, 3, 4 | New `tests/integration/test_hidden_equivalence.py` (below). |
| 5 | New `tests/unit/test_hidden_service.py`, one test per item: re-import classification (`original_row_counts`); delete-import prompt count and deletion; category count and category delete move; merchant rename count and rename; learned-rule re-categorisation and its moved count; rule match counts; resolved uncategorised flag swept. Assert the hidden row's values afterwards. |
| 6, 8 | New `tests/integration/test_hide_routes.py`: the form's action and exact fields in both the HTMX fragment and the full page; 303 to `next`; unsafe `next` falls back to `/transactions`; every address in criterion 8 answers 404; unknown and twice-hidden id 404; 403 without CSRF; logged-out redirect. |
| 7 | `test_hidden_service.py`: category, note, `reviewed`, `categorised_by`, flags and learned rules are the same before and after; only `hidden` differs. |
| 8 (service) | `test_hidden_service.py`: `update_card`, `update_group`, `undo_group`, `undo_reviewed`, `card_of` raise `TransactionNotFoundError` for hidden ids; a group with one hidden member acts on the rest only. |
| 3 (defensive reads) | `test_hidden_service.py`: `uncategorised_ids` and `batch_purchases` omit a hidden row of the batch (no flow can reach this, so the equivalence test cannot). |
| 9 | `test_hide_routes.py`: hide every row of an import, then the import-done page is 200 with `spend-added` zero; dashboard, list, insights and Settings show their no-data wording. |
| 10 | Existing performance tests. One `@pytest.mark.browser` test in `test_hide_routes.py`'s browser counterpart (`test_transaction_details_browser.py`): at 390 px open the drawer, all four footer buttons are inside the viewport, press Hide, the row is gone. |
| 11 | AT-109 to AT-118 and the full suite; `factory/validate all`. |

### Equivalence test

Two apps on two data directories (the second built with `create_app(Settings(data_dir=...), clock=fake_clock)` used as a `TestClient` context manager), each a `Site` seeded by the same real imports, budget and category edits. In database A call `hidden.hide`; in database B call `transactions.delete_transaction` for the same ids. Then call each service below on a session from `client.app.state.session_factory` and assert equal:

- `transactions.list_transactions` for every month, all months, and once each with search, category and type; `newest_editable_id`
- `reports.monthly_dashboard` for each month and `month=None`
- `insights.insights_for_month(..., suggest=True)` for each month, `top_recommendations`, `budgets.suggest_budgets`
- `review.review_items`, `review.unreviewed_count`
- `settings.get_settings`
- `imports.get_import_summary` and `review.batch_flag_summary` for each batch
- `"".join(export.transactions_csv(session))`
- then import the same further statement into both and compare `review_items`, the new batch's flag summary, and the `(transaction_id, code, params)` flag rows of the new batch

The last row of the last seed import must stay visible: SQLite reuses the highest deleted id, which would make the two databases' ids differ.

The hidden set must make each query matter; a row set that leaves a query's result unchanged proves nothing. Include among the hidden rows: the only row of the latest month; the earliest row, such that a later import's new merchant over the limit has 3 months of history only if it is counted; large purchases that raise a category median; a merchant's earlier first payment (so the later import flags it as new); the latest charge of a recurring series (price change); the only selected-month charge of an otherwise recurring merchant; a recurring merchant's first charge; a fee line; frequent small purchases; a refund; a repayment; a flagged uncategorised row; one member of a two-row review group; and a row in a budgeted category. Assert at least once that the results differ from the same data with nothing hidden or deleted for the headline reads (dashboard, insights, CSV).

Check the test bites: temporarily remove `VISIBLE` from one subquery (for example `billed_in_month`) and see it fail, then restore.

## Risks

- A missed `VISIBLE` gives wrong totals with no error. The equivalence test is the guard, and it is only as good as its data.
- `VISIBLE` may stop SQLite using a covering index for `month_range` and `months_with_data_until`. The performance tests show whether it matters; ADR-011 allows no new index.
- With everything hidden, the list shows "No transactions yet" with no way back until T042 adds **Show hidden**. This is expected within M6.
- `get_transaction` now runs a `select`, which autoflushes. No caller holds unflushed invalid state at that point.

## Decisions

- Hide is its own form after the edit form, and the footer button joins it with the `form` attribute: no nested forms, only `csrf_token` and `next` are sent, and it works without JavaScript.
- Hide is a plain form post with no HTMX, answered 303 to `next`, the same as the Delete question.
- Footer order is Delete, Hide, then Cancel, Save; Hide is neutral secondary (it is reversible), with tighter phone padding so four buttons fit 390 px.
- `flagged_pairs`, `flags_for` and the other flag-table statements stay unchanged: ADR-011 lists neither, and they only avoid duplicate flags or read flags of ids a visible query already chose.
