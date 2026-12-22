# Change PRD — Spend Tracker: hide transactions

## Goal

After an import, some rows shouldn't be part of the user's records at all, for all sorts of reasons. While going through the Review page, the user wants a quick, delete-like button that takes a row out. The row isn't deleted: it is **hidden**, so it isn't factored in anywhere, and the user can unhide it in the future.

## Changes to Existing Features

### Feature 5 (Anomalous payment review): review cards

**Today:** a review card can be given a category or a note, or marked reviewed. The only way to get rid of a transaction is to open it from the transactions list and delete it.

**New:** single cards and group cards also have **Hide** (New Features, 1). Everything else on the cards, including their existing forms and routes, stays as it is.

Example: the Review page shows a card for `SQ *EXAMPLE WINE CELLARS BRIGHTVALE` $55.35 → today it offers **Mark reviewed**; now it offers **Mark reviewed** and **Hide**.

### Feature 8 (Editing transactions): the edit drawer

**Today:** the drawer offers Delete, Cancel and Save.

**New:** (assumed) it also offers **Hide**, so transactions that were never flagged for review can be hidden too. **Delete** is unchanged: it is permanent, and re-importing the statement brings the transaction back.

Example: the user opens a `WOOLWORTHS 1234 SYDNEY` purchase, which was categorised automatically and never appeared on Review, and presses **Hide** → it leaves the transactions list.

### Feature 6 (Transactions list): showing hidden transactions

**Today:** the list always shows every transaction that matches the month, search, category and type.

**New:** hidden transactions are left out, and (assumed) the list has a **Show hidden** link that opens a view of only the hidden ones (New Features, 3).

Example: November 2026 has 6 transactions and the user hides one → the list shows 5, and the summary's count and spend cover those 5.

**Acceptance tests affected:** none should change. With nothing hidden, every page shows what it does today. In particular:
- AT-054 to AT-060 and AT-082 to AT-089 (review cards and groups) must pass unedited, so Hide is separate from the existing `/review/{id}` and `/review/group` forms.
- AT-030, AT-031 and AT-046 (duplicates), AT-049 (delete a transaction) and AT-050 (delete an import) must pass unedited.

## New Features

### 1. Hide from the Review page

- A single card's **Hide** hides that transaction with one press and no confirmation question. The card leaves the list and the unreviewed count falls by 1.
- A group card has **Hide all**, which hides every transaction in the group, and a **Hide** on each row, which hides only that one. Neither asks for confirmation. A group left with one transaction becomes a single card.
- A toast confirms it (`Hidden · SQ *EXAMPLE WINE CELLARS BRIGHTVALE, $55.35`) with an **Undo** link that unhides exactly what was just hidden.
- Hiding never changes the transaction's category, note or reviewed state, and never creates a learned rule. (assumed) Anything typed on the card but not saved is discarded.

**How you'd know it works** (the Layout A fixture statement from Feature 2, imported into an empty database):
- On Review, press **Hide** on `SQ *EXAMPLE WINE CELLARS BRIGHTVALE` $55.35 → the card leaves, the badge falls by 1, no rule is created, and November 2026 spend goes from `$93.35` to `$38.00`.
- Press **Undo** on the toast → the card is back and November 2026 spend is `$93.35`.
- The `EXAMPLE PROVIDORE` group card holds $13.00 and $38.00. Press **Hide** on the $38.00 row → a single card for $13.00 is left and November 2026 spend falls by $38.00.
- Press **Hide all** on that group card instead → the whole card leaves, the badge falls by 2 and November 2026 spend falls by $51.00.

### 2. Hidden transactions aren't counted anywhere

A hidden transaction is treated as if it didn't exist in:
- the transactions list, its counts, its spend and its months;
- the dashboard: totals, comparisons, averages, charts, top merchants and the choice of latest month;
- insights, budgets' spending and Suggest budgets;
- the Review page and the unreviewed count;
- the checks run on later imports: category medians, first payment to a merchant, recurring payments, and the 3 months of history;
- the spend shown on the import-done page;
- the CSV export.

It is still there for these, so that hiding is safe to undo:
- **Duplicate detection:** a hidden transaction still counts as already imported. Importing its statement again lists it as a duplicate and it stays hidden.
- (assumed) **Import history:** the saved `imported` and `duplicates` counts don't change. Deleting an import also deletes its hidden transactions, and the number in the confirmation question includes them.
- (assumed) **Categories, merchant renames and learned rules:** changes that apply to past transactions apply to hidden ones too, so an unhidden transaction is up to date. Counts in those questions include them.

(assumed) Hiding or unhiding doesn't re-run the review checks on other transactions.

**How you'd know it works:**
- Hide the $55.35 purchase, then import the same statement again → `0 to import`, 7 duplicates, and the purchase is still hidden.
- Hide the only transaction in the latest month → the dashboard opens on the latest month that still has a visible transaction.
- `NETFLIX.COM` $16.99 is charged monthly for 4 months; hide all 4 → it is not in the subscriptions list on Insights.
- Hide the $55.35 purchase, then export the CSV → that purchase is not in the file.
- Hide a transaction and restart the app → it is still hidden.

### 3. See and unhide hidden transactions

- (assumed) **Show hidden** on the transactions list opens a view of all hidden transactions from every month, newest first, with the date, description, category and amount of each. It is available even when every transaction is hidden. With none hidden it says `No hidden transactions`.
- Each row has **Unhide**, which works with one press. (assumed) Hidden transactions can't be edited until they're unhidden.
- An unhidden transaction counts everywhere again, with the category and note it has. (assumed) If it was still waiting for review when it was hidden, and still has a review reason, it returns to the Review page.

**How you'd know it works:**
- Hide the $55.35 purchase from Review, open **Show hidden** → it is listed. Press **Unhide** → it leaves that view, is back in the November 2026 list and on Review, and November 2026 spend is `$93.35`.
- Mark a transaction reviewed, hide it from the edit drawer, then unhide it → it is in the transactions list and not on Review.

## Compatibility

No breaking changes. The existing routes and forms, and the columns of the CSV export, stay the same. The database needs a migration to record that a transaction is hidden. It runs automatically on start-up, and every existing transaction starts as not hidden.

## Stack Changes

None. The new controls use the existing stack and styling (Tailwind 4 + daisyUI 5, tokens from `factory/design/`), match the current cards, drawer and list, and work on a phone.

## Out of Scope

- Hiding rows on the import preview, before the import is confirmed.
- (assumed) Automatically hiding future transactions from a merchant.
- (assumed) Recording a reason for hiding (the existing note can be used).
- (assumed) Selecting several transactions in the transactions list to hide or unhide together.
- Changing how Delete works.

## Environment

None.
