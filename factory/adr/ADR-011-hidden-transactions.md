# ADR-011: Hidden transactions

Date: 2026-12-22

## Status

Accepted (RUN-2026-12-22-PROJECT-ARCHREV)

## Context

Increment 4 (`factory/prds/004-import-fixes.md`) lets the user hide a transaction. A hidden one is left out of every list, total, chart, check and export, but still counts as imported, stays in its import and follows category, merchant and rule changes. About twenty queries in five repositories and two services read `transaction`; one that forgets the condition gives wrong totals with no error. ADR-004 has no hidden state. Earlier acceptance tests must pass unedited.

## Decision

**Storage.** `transaction.hidden`, `Boolean NOT NULL`, ORM default false and server default false, added by Alembic revision `0011`. A hidden row keeps everything else, its flags included. No new index.

**One predicate.** `db/repositories/visibility.py` defines `VISIBLE` (`Transaction.hidden.is_(False)`) and `HIDDEN`. Every query that counts or shows transactions adds `VISIBLE` explicitly, subqueries included. No query spells the condition itself.

**Visible only:**

| Module | Reads |
|---|---|
| `repositories/transactions.py` | `month_range`, `_conditions` (so `list_page` and `count_and_spend`), `get_transaction`, `newest_editable_id`, `spend_by_month_for_batch`, `repayments_for_batch`, `export_records` |
| `repositories/reports.py` | all queries |
| `repositories/insights.py` | all queries, including the "billed in this month" subqueries |
| `repositories/flags.py` | `uncategorised_ids`, `earliest_transaction_date`, `batch_purchases`, `category_purchase_history`, `first_positions` (all three selects), `merchant_purchase_history`, `_is_open` (so card counts, keys, members and group saves), `unreview`, `unreviewed_count`, `flagged_transaction`, `batch_code_counts`, `batch_flagged_total` |
| `services/settings.py` | the transaction count and date range on Settings |

`get_transaction` returning None for a hidden row makes its edit, save, revert and delete addresses answer 404. `review.undo_reviewed` uses it in place of `session.get`.

**Hidden rows included** (unchanged queries): `original_row_counts` (duplicates), `count_for_batch` and the import delete cascade, `category_counts`, `move_category`, `recategorise_candidates`, `set_categories`, `merchants.count_transactions`, `merchants.rename_transactions`, `rules.match_inputs`, `clear_resolved_uncategorised`. The saved `imported` and `duplicates` counts are never recounted.

A new query on `transaction` must be one of the two kinds; a visible-only one is added to the equivalence test below.

**Proof by equivalence.** One integration test builds the same data twice: in one database some rows are hidden, in the other those rows are deleted. Every visible-only read (services and CSV, and the flags raised by a later import) must give equal results. Separate tests cover each "included" item.

**Use cases** live in `services/hidden.py`: hide ids, unhide ids, and the paged hidden list. Hiding changes only `hidden`: no category, note, reviewed state, rule or flag, and no checks or sweep run. One commit. Ids already in the asked state, or unknown, are skipped; when none is left the answer is 404.

**Routes.** All POSTs carry CSRF and work as plain forms. No existing route or form changes.

| Route | Use |
|---|---|
| `POST /review/hide` | Field `transaction_ids` (ids joined with `.`) and `page`. A single card's Hide, a group row's Hide and Hide all differ only in the ids. |
| `POST /review/hide/undo` | `transaction_ids`: unhides exactly what the toast carries. |
| `POST /transactions/{id}/hide` | The edit drawer; `next` as for Delete. No toast. |
| `GET /transactions/hidden?page=N` | Every hidden transaction, newest `(date, id)` first. Ignores the list's filters. |
| `POST /transactions/{id}/unhide` | Returns to the hidden view. |

The `/review/hide` routes are declared before `/review/{transaction_id}`.

**Added in increment 5** (ADR-012, ADR-013): selecting all matching transactions, finding the nearest transaction date, the bulk category update and the delete of several transactions are all visible-only and join the equivalence test.

## Consequences

- A forgotten `VISIBLE` in a listed query fails the equivalence test (increment 6, ADR-014, adds the Reporting aggregates, biggest purchases, a merchant's transactions and Insights' spend by month, category and merchant; all visible-only and in the test). A wholly new query still relies on the rule being followed.
- With nothing hidden every query returns what it did before.
- A month, or the whole database, with only hidden rows behaves as if empty. **Show hidden** must be on the list's empty state too, and the import-done page must render with no months.
- An older version run on the migrated database would count hidden rows again or refuse to start. The revision is additive, so ADR-007 needs no MAJOR bump.

## Alternatives Considered

- **A global ORM filter** (`do_orm_execute` with `with_loader_criteria`): nothing to remember, but it acts invisibly, misses `session.get` and identity-map hits, and every "included" query would have to opt out. Rejected.
- **A separate `hidden_transaction` table:** reads need no condition, but hiding would move rows and their flags, and duplicates, renames, rules and import deletion would each have to read both tables. Rejected.
- **A database view of visible rows:** needs a second mapped entity in every query and extra migration handling for no more safety. Rejected.
