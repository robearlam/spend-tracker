# Change Intake — Increment 2

PRD: factory/prds/002-change.md
Date: 2026-12-22

## Summary <!-- required -->

On the Review page only, a merchant with 2 or more flagged, unreviewed transactions is shown as one group card instead of one card each. The card shows the merchant, the count, the total and each transaction with its date, description, amount and reason chips. Its category picker, note, "Just this once" option and Mark reviewed button act on every transaction in the group, and Undo puts the whole group back. A merchant with one open transaction keeps today's card. Grouping is worked out when the page is shown, from stored merchant names. There is no data migration and no stack change.

## Behaviour Changes <!-- required -->

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| "a merchant with 2 or more flagged, unreviewed transactions is shown as one group card (New Features, 1) instead of one card per transaction. A merchant with only one keeps today's single card, unchanged." | None | Nothing superseded. New tests cover the group card. |
| "group cards and single cards are sorted together by their newest transaction's date, newest first." | None | Nothing superseded. New tests cover the order. |
| "Pagination counts cards (a group is one card), and a group is never split across pages." | None | Nothing superseded. Integration tests that fill a page with one merchant are rewritten. |

The unreviewed count is restated as unchanged: it still counts transactions. The PRD says no acceptance test should change, so none may be superseded in this increment.

## New Behaviour <!-- required -->

- **Grouping.** All of a merchant's flagged, unreviewed transactions form one group, whatever they were flagged for.
- **Group card.** Merchant name, `N transactions`, total amount, and for each transaction its date, printed description, amount and own reason chips. One category picker, one note field, one rule offer ("Just this once") and one Mark reviewed button.
- **Group actions.** A chosen category is set on every transaction in the group, marks them all reviewed and creates a learned rule unless "Just this once" is used. A note is saved on every transaction. Mark reviewed marks every transaction reviewed. All of this is one unit of work.
- **Mixed categories.** The picker starts on `Keep current categories`, and Mark reviewed then leaves each category as it is.
- **Undo.** The "Marked reviewed" toast's Undo returns the whole group to the list, without reverting categories or rules.
- **Needed to support it.** A way to page by card while counting transactions, a group save and group undo (the existing single-transaction route and form keep working), a group template, and re-rendering on the page when a save changes a group (shrinks it, or recategorises some of it). A group left with one transaction must become a single card.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f05_anomalies.py` — `review_items`: design keeps it working
- `tests/acceptance/test_f05_anomalies.py` — `review_update`: design keeps it working
- `tests/acceptance/test_f05_anomalies.py` — `review_count`: design keeps it working

These are methods of the shared driver `tests/support/site.py`, which stands between the tests and the pages:

- `review_items` reads only elements with test id `review-card`, one transaction per element, with child test ids `description`, `merchant`, `amount`, `category`, `review-reason`, a `<time>` and `data-id`.
- `review_update` looks for a form with `action="/review/{id}"` carrying `csrf_token`, `note_included`, `page`, `category_id`, `note` and `rule_keyword`.
- `review_count` reads the `review-count` badge. The count stays per transaction.

AT-060 drives three `EXAMPLE BAKERY` transactions through the first two, and these become a group card. The design must let the driver list each grouped transaction and categorise from the group. It can do this through the page markup, or by changing how the driver works without changing what it returns (the driver's stated contract). The test file is not edited.

## Conflicts <!-- required -->

1. **AT-060 drives a group, not a single card.** The PRD says AT-054 to AT-060 pass unedited because "single-transaction cards keep today's markup and form, which is how the existing tests find and drive them". AT-060 finds and drives an `EXAMPLE BAKERY` card, and there are three bakery transactions, so it will be a group. Reading: AT-060 stays active and unedited, and the design handles it as under Contract Impact.
2. **Undo after choosing a category.** The PRD says Undo "puts the whole group back in the review list". Today, choosing a category deletes each affected `couldn't categorise` flag (`clear_resolved_uncategorised`), and a transaction with no flag is not listed even when unreviewed. So a transaction flagged only for that reason would not come back (from reading the code, not run). Restoring the flag alone is not enough, because the next categorising save sweeps it away again. Reading: the PRD's explicit group statement holds, so group Undo returns every transaction in the group, with categories and rules unchanged. The design must keep them listed. The single-card Undo stays as it is today, and `couldn't categorise` stays cleared for transactions once categorised and reviewed.
3. **Hand-categorised transactions.** Feature 4 says transactions the user has categorised by hand are never changed, while the group picker sets "every transaction in the group". A group can contain one (categorised in the edit drawer, still flagged for another reason). Reading: choosing on the group card is itself a hand choice for each listed transaction, so it applies to them all. The protection is unchanged for automatic re-categorisation and for transactions outside the group.
4. **Notes that differ.** The PRD saves one note on every transaction. Today a blank note field clears the note, so a blank group field could wipe different notes already saved. Reading: if all notes match, the field is pre-filled and behaves as today. If they differ, a blank field keeps each note, and typed text replaces them all.
5. **"Just this once" ticked.** The PRD describes a box to tick. The existing card has an `Always categorise <keyword>` box that is unticked for just this once. Reading: the group card reuses the existing control, including the editable keyword.

## Assumptions <!-- required -->

- The PRD's `(assumed)` items are accepted as written.
- "Same merchant" means the stored merchant name, after any rename or alias, compared ignoring case and repeated spaces (`merchant_key`), as learned rules compare it. A transaction renamed with "Just this transaction" groups under its new name.
- The group holds only flagged, unreviewed transactions. Others of that merchant are affected only by the existing learned-rule behaviour.
- A save acts on the transactions shown on the card that are still open. One that became flagged after the page was loaded is left for review.
- The total is the signed sum, with refunds subtracted from purchases.
- Within a group, transactions are listed oldest first, as in the PRD's example. Cards with the same newest date are ordered by newest transaction id, as today.
- If all transactions in a group share a category, the picker starts on it. Mark reviewed without changing it creates no rule, as today.
- Pager text ("1–50 of N") counts cards. The navigation badge, dashboard callout and "To review" tab count transactions.
- The group toast names the merchant, the number of transactions and the total.
- The group card matches the current card's look. The PRD names no mockup for it.
- `factory/packs/` does not exist, so no pack needs apply.

## Risks <!-- required -->

- **Merchant normalisation makes groups larger than descriptions suggest.** Trailing numbers are stripped, so `UNKNOWN SHOP 000` to `UNKNOWN SHOP 050` are one merchant. Several integration tests in `test_review_routes.py` that expect 51 cards (paging and reload-note tests) collapse to one card, as do the tests using two `ACME WIDGETS PTY` cards.
- **Affected tests beyond the file the PRD names.** `tests/integration/test_review_browser.py::test_always_categorise_removes_the_twin_card_without_a_reload` also expects one card per transaction. Unit tests of `review_items` paging and the screen captures may need the same treatment. None of these are acceptance tests.
- **Group size is unbounded.** One card can hold hundreds of rows, so a page of 50 cards can be very large, and a save must not do per-row work that grows badly.
- **In-place updates.** A save can change other cards through a keyword rule, including part of a group. The current snapshot compares single transaction cards only.
- **Bulk mistakes.** One press now changes many transactions, and Undo does not restore categories or notes.
- **Narrow screens.** The per-transaction rows need to work on a phone and without JavaScript, under the existing CSP.
