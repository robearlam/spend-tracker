# ADR-013: Transactions timeframes and bulk changes

Date: 2026-12-24

## Status

Accepted (RUN-2026-12-24-PROJECT-ARCHREV)

## Context

Increment 5 (`factory/prds/005-change.md`) lets the Transactions page show a week, month, year, all time or a custom range, delete a row without opening it, and change the category of or delete many rows at once. Existing `?month=` addresses must show what they show today, unit and integration tests use `list_transactions` as it is, and everything must work under the CSP, with CSRF and as plain forms. No earlier ADR covers the list's period or changes to several transactions.

## Decision

### Timeframes

**Address.** `month=YYYY-MM` and `month=all` (All time) as before; new `week=YYYY-MM-DD` (any day of the week, Monday to Sunday), `year=YYYY`, and `from=YYYY-MM-DD&to=YYYY-MM-DD` (custom, both included). If `from` or `to` is present the view is custom, else `week`, `year`, `month` in that order.

**Logic.** `domain/periods.py` (pure) holds the period kinds, parsing, bounds as (first day, day after the last), the previous and next period and the period containing a day. It uses `domain/months.py` for months. The repository filter `TransactionFilters.date_range` is unchanged.

**Service.** `list_transactions(...)` keeps its parameters and gains keyword-only `week`, `year`, `date_from`, `date_to` (all default None) and, on the result, a `timeframe` view: kind, label, the query parameters of this period, of previous and next, and of each choice in the picker, and any range error. `month`, `all_months` and `picker` keep their meaning for month and all time.

**Rules.**
- A month outside the data falls back to the latest month, as today. A week or year wholly before the data shows the first one with data, wholly after it the last. A period inside the data with no rows is shown empty. Arrows step one period and stop at the first and last period with data.
- A picker choice targets the period containing the last day of the one shown (for all time, the last date with data). If that period has no transaction, it targets the one holding the nearest transaction date on or before that day, else the first after it. "With data" ignores the search and filters.
- Custom range starts as the first and last day of the timeframe shown (all time: of the data). The form also posts `shown_from` and `shown_to`, the range listed. With a missing date or `to` before `from`, the page lists the shown range and, for the order error, shows `The end date must be on or after the start date` with the typed values. With no usable shown range it falls back to the latest month.
- Weeks are labelled with both dates in the account's date format, years `2026`, `month=all` is `All time`. Filtered empty lists keep `No transactions match`; an empty month keeps its message; an empty week, year or custom range says `No transactions in this timeframe`.
- Every link and form of the page (filters, clear, paging, edit and delete `next`) carries the timeframe's parameters. The navigation carries only a chosen month, as today.
- The Dashboard and Insights keep their month picker.

### Row delete

A link to the existing `/transactions/{id}/delete?next=<current address>` with `data-dialog-open`. No new route. A `next` whose page is now past the end is clamped as today. On a phone the button and the checkbox sit above the pencil link's full-card tap area.

### Bulk changes

**Markup.** The list section is one `<form id="bulk-form" method="post">`; each row has a checkbox named `ids`. Hidden fields state what is listed: `date_from` and `date_to` (the resolved first and last day, both empty for all time), `q`, `category`, `type`, `total`, and `next`. The bar's category select is named `bulk_category`. The header checkbox (present on phones too), the count, `Select all N matching transactions` (which sets `all_matching`) and **Clear** need `app.js`, which also hides the bar while nothing is ticked. Without JavaScript the bar is always shown and acts on the ticked rows.

**Routes** (all CSRF, plain forms answered by 303 to `next`; the paths cannot collide with `/transactions/{id}/...`):

| Route | Use |
|---|---|
| `POST /transactions/bulk-category` | **Apply** |
| `POST /transactions/bulk-delete/ask` | `Delete N transactions? This can't be undone. Importing their statements again brings them back.` (dialog into `#dialog` with HTMX, else a page; the selection travels on as hidden fields). Changes nothing. |
| `POST /transactions/bulk-delete` | Deletes the selection, repayments included |

**Selection** (`services/bulk.py`). Either the posted ids, or, with `all_matching`, every `VISIBLE` transaction matching exactly the posted dates and filters, with no clamping or fallback. A bulk change does nothing and says so when an id is unknown or hidden, a posted date, category or type is not usable, or the number matching differs from `total`. So a delete never covers more, or other, rows than the question counted. With no selection, or no category for Apply, nothing changes.

**Category.** One commit. Repayments are left and counted as skipped. Rows already in the category are left untouched but counted as moved. The rest get the category and `categorised_by = user` in chunked `VISIBLE` updates, then the one sweep `clear_resolved_uncategorised`. No rule is learned, `recategorise_matching` does not run, nothing is marked reviewed.

**Delete.** One commit, `delete_visible` (ADR-012).

**Message.** The redirect adds `bulk=moved|deleted|stale`, `n`, `skipped` and `to=<category id>` to `next`. The page words the toast from these numbers and the category's name, ignoring anything unusable, and leaves them out of its own links.

## Consequences

- `?month=` addresses, the driver's `category` filter options and the edit and delete forms are unchanged, so acceptance tests pass unedited.
- Week, year and all-time summaries are the same two aggregate queries as a month.
- A refused bulk change loses the ticks.
- Integration tests of the month picker's `All months` label are updated.

## Amendment (increment 6, Reporting)

Added by RUN-2026-12-28-PROJECT-ARCHREV. See ADR-014.

- The timeframe rules above now serve Reporting too: the resolver and `TimeframeView` live in `services/timeframes.py` and the picker is a shared macro. The Transactions page and `list_transactions` behave as before.
- The navigation carries a chosen month to Reporting as to the other month pages. The Dashboard and Insights still have only the month picker.

## Alternatives Considered

- **One `period=&start=` pair for every timeframe:** tidier, but changes the month addresses the PRD keeps.
- **Send every matching id for "select all":** passes Starlette's 1,000-field limit and the 64 KB form cap.
- **A selection stored server side:** a new table, which needs a migration.
- **Delete a range by condition without the count check:** an import in between would delete rows the user never saw.
- **Loop over `save_edit`:** one commit per row, so not all or nothing.
- **HTMX in-place row updates after a bulk change:** day groups, count, spend and paging all change; a redirect is simpler and leaves nothing selected.
