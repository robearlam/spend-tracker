# T046 — Select rows and assign a category in bulk
Epic: E16
Milestone: M7
Depends on: T045
Size: L
Priority: 70
Acceptance tests: AT-149, AT-150, AT-151, AT-153, AT-154

## Summary

Rows can be ticked, one, a page or every match, and given a category in one change (PRD 005 New Feature 4, ADR-013).

## Scope

In scope: row and header checkboxes; the bulk bar with count, `Select all N matching transactions`, category picker, **Apply** and **Clear**; `services/bulk.py`; `POST /transactions/bulk-category`; the result message; `CHANGELOG.md`.

Out of scope: bulk delete and the row delete button (T047); changing anything but the category; learning rules; offering to remember the choice.

## Acceptance Criteria

- The list is one `<form id="bulk-form" method="post">`. Each row has a checkbox `name="ids"` with the transaction id as value (test id `row-select` on the input); a header checkbox (test id `select-all`, on phones too) selects or clears the page. Hidden inputs `csrf_token`, `date_from`, `date_to`, `q`, `category`, `type`, `total` and `next` state what is listed.
- The bar (test id `bulk-bar`) has `bulk-count` (`3 selected`), a select `name="bulk_category"`, buttons **Apply** and **Clear**. With JavaScript it is hidden while nothing is ticked; without, it is always shown and acts on the ticked rows.
- When every row on the page is ticked and there are more pages, a button (test id `bulk-select-matching`) reads `Select all N matching transactions`; it posts `all_matching` and covers exactly the visible transactions in the timeframe and filters, resolved on the server. Unticking any row returns to the page's ticked rows. A selection does not carry to another page, timeframe or filter.
- Apply sets the category as a by-hand choice on each transaction: no learned rule, no other transaction changed, nothing marked reviewed, resolved `couldn't categorise` flags cleared. Repayments are left and reported: `2 transactions moved to Shopping. 1 repayment skipped.` Rows already in the category count as moved.
- All or nothing, in one commit: an unknown or hidden id, unusable posted values or a matching count that differs from `total` change nothing and say so. No selection or no category changes nothing.
- Afterwards (303 to `next`) the user is on the same timeframe and filters with nothing selected; the message parameters are not carried into the page's own links.
- The bar's picker does not use the name `category`, which stays the filter. CSRF and login are required. Stays quick at about 20,000 transactions.
- Works at phone width (checkbox above the card's tap area), light and dark, no CSP errors.
- AT-149 to AT-151, AT-153 and AT-154 are enabled and pass; earlier tests pass unedited.

## Notes

The driver's `bulk_apply` reads the hidden inputs of `#bulk-form`.
