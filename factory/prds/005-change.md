# Change PRD — Spend Tracker: faster reviewing and bulk changes

## Goal

Make day-to-day tidying of transactions quicker. Reviewing becomes one continuous list, and unwanted transactions can be deleted right there. The Transactions page can show other timeframes than a month, delete a row without opening it, and change or delete many rows at once. Two small fixes go with it: stray text that overlaps the dashboard's "Spend over time" chart is removed, and the app gets a favicon so its browser tab is easy to find.

## Changes to Existing Features

### Feature 5 (Review page): continuous scrolling instead of pages

**Today:** the Review page shows 50 cards at a time, with a `1–50 of 51` range and **Previous** / **Next** buttons.

**New:** the first 50 cards are shown, and the next 50 are added below as the user nears the end of the list, until every card is loaded. The range and the Previous / Next buttons are gone.

- Cards keep today's order, and a merchant's group card is still one card that is never split between loads.
- Reviewing, hiding or deleting cards before scrolling on must never cause a later card to be skipped or shown twice.
- A card that leaves the list doesn't move the user back to the top or lose what they typed on other cards.
- The `To review` count still covers every unreviewed transaction, not only those loaded so far.
- (assumed) While loading, a loading indicator shows at the end of the list. If loading fails, it says `Couldn't load more` with a **Try again** button.
- (assumed) Each load ends with an ordinary link to the next 50 cards (`rel="next"`, `/review?page=2`), which the scrolling uses and which works without JavaScript. Existing `/review?page=N` addresses keep working.
- (assumed) **Undo** on a toast reloads the list from the top, as it does today.

Example: 51 cards are waiting → the page opens with 50; scrolling to the end adds the 51st below them, with no button to press.

Example: 51 cards are waiting; the user marks the first 3 reviewed, then scrolls down → the 51st card appears once, and all 48 remaining cards have been shown.

### Feature 5 (Review page): Delete on the cards

**Today:** a card offers **Mark reviewed** and **Hide**. Deleting a transaction means finding it on the Transactions page and opening its edit drawer.

**New:** cards also have **Delete** (New Features, 1). **Mark reviewed** and **Hide** are unchanged.

Example: the card for `SQ *EXAMPLE WINE CELLARS BRIGHTVALE` $55.35 offers **Mark reviewed** and **Hide** today; now it offers **Mark reviewed**, **Hide** and **Delete**.

### Feature 6 (Transactions page): the month picker becomes a timeframe picker

**Today:** the page shows one calendar month, with arrows to the previous and next month. All months together can only be reached by typing the address `/transactions?month=all`.

**New:** the user chooses the timeframe (New Features, 2). The page still opens on the latest month with data, and existing `/transactions?month=2026-11` and `/transactions?month=all` addresses show what they show today. The Dashboard and Insights keep their month picker.

Example: opening Transactions with data up to November 2026 shows `November 2026`, as today; the user can now switch to `2026` and see the whole year.

### Feature 8 (Transactions page): row actions

**Today:** each row has an edit button only. Deleting is done from the edit drawer, one transaction at a time.

**New:** each row also has a delete button (New Features, 3) and a checkbox for bulk changes (New Features, 4). The edit drawer, including its own Delete and Hide, is unchanged.

Example: the `EXAMPLE CARAVAN PARK BRIGHTVALE` row has only a pencil button today; now it has a checkbox, the pencil and a delete button.

### Feature 6 (Dashboard): remove the text over the "Spend over time" chart

**Today:** the text `Spend by month and category, the 12 months to December 2026` is visible on the chart and overlaps the category legend. It is the caption of a table meant only for screen readers.

**New:** that text no longer appears on the page. The chart, its `Spend over time` heading, its legend and its data are unchanged. (assumed) The table for screen readers stays, invisible, and is labelled by the `Spend over time` heading instead.

Example: open the dashboard for December 2026 → the "Spend over time" panel shows its heading, the category legend and the chart, with no other text over them.

### Acceptance tests affected

None should change; all must pass unedited. In particular:

- AT-088 (a page counts cards and never splits a group) still holds: each load is 50 cards and links to the next.
- AT-054 to AT-060, AT-082 to AT-089 and AT-119 to AT-123 (review cards, groups, Undo and Hide): Delete is separate from the existing review and hide forms.
- AT-045 to AT-049 (editing and deleting), AT-109, AT-110 and AT-124 to AT-128 (hidden transactions).
- AT-003, AT-004 and AT-044 (dashboard and the month addresses).

**Other tests affected:** integration tests that check the Review page's range, Previous / Next buttons or `review-pager` element (in `tests/integration/test_review_routes.py`, `test_review_group_routes.py` and `test_review_hide_routes.py`), and those that check the Transactions page's month picker (`tests/integration/test_transactions_routes.py`), may be updated to match the behaviour described here.

## New Features

### 1. Delete from the Review page

- A single card has **Delete**, which deletes that transaction. A group card has **Delete all**, and a **Delete** on each of its rows, in the same way as Hide.
- Each asks for confirmation first, because deleting can't be undone: the existing delete question for one transaction, and `Delete all 3 transactions from EXAMPLE BAKERY?` for a group. **Cancel** changes nothing.
- After confirming, the transaction leaves the list and the unreviewed count falls by the number deleted. A group left with one transaction becomes a single card.
- It is the same permanent delete as elsewhere: the transaction is gone from every page and total, and importing its statement again brings it back. No learned rule is created.
- (assumed) A toast confirms it (`Deleted · SQ *EXAMPLE WINE CELLARS BRIGHTVALE, $55.35`), without Undo.

**How you'd know it works** (the Layout A fixture statement from Feature 2, imported into an empty database):
- On Review, press **Delete** on `SQ *EXAMPLE WINE CELLARS BRIGHTVALE` $55.35 and confirm → the card leaves, the badge falls by 1, and November 2026 spend goes from `$93.35` to `$38.00`.
- Press **Delete**, then **Cancel** → nothing changes.
- The `EXAMPLE PROVIDORE` group card holds $13.00 and $38.00. Press **Delete** on the $38.00 row and confirm → a single card for $13.00 is left.
- Press **Delete all** on that group card instead and confirm → the card leaves, the badge falls by 2 and November 2026 spend falls by $51.00.
- After deleting the $55.35 purchase, import the same statement again → `1 to import`, 6 duplicates.

### 2. Timeframes on the Transactions page

- The user picks one of: **Week**, **Month**, **Year**, **All time** or **Custom range**. Month is the default each time the page is opened from the menu.
- For Week, Month and Year, the arrows move to the previous and next week, month or year. As today, they stop at the first and last period with data. All time and Custom range have no arrows.
- **Custom range** has a From and a To date, and both days are included. (assumed) They start as the first and last day of the timeframe being shown, and both are required. A To date before the From date shows `The end date must be on or after the start date` and leaves the list as it was. A range with no transactions shows `No transactions in this timeframe`.
- (assumed) Weeks run Monday to Sunday and are labelled with their dates in the user's date format (`26/10/2026 – 01/11/2026`). Years are calendar years (`2026`).
- (assumed) Switching timeframe shows the period containing the last day of the one being shown, or the nearest period with data.
- Search, category and type filters stay on when the timeframe changes, and the count and spend above the list cover the whole timeframe with those filters.
- (assumed) The timeframe is part of the page's address, so it survives reload, paging, and editing or deleting a row.
- (assumed) The list keeps its pages of 50 transactions.

**How you'd know it works** (the Layout A fixture statement, imported into an empty database):
- Month, November 2026 → 6 transactions, spend `$93.35`.
- Year, 2026 → 7 transactions, spend `$177.60`.
- Week, 26/10/2026 – 01/11/2026 → 5 transactions (the $84.25 supermarket purchase on 31/10 and the four purchases on 01/11), spend `$192.60`. Next week → 1 transaction, the $15.00 refund, spend `-$15.00`.
- All time → 7 transactions, no arrows.
- Custom range, 31/10/2026 to 04/11/2026 → 6 transactions (everything except the repayment on 10/11), spend `$177.60`.
- Custom range, 04/11/2026 to 31/10/2026 → `The end date must be on or after the start date`; the list doesn't change.
- Year 2026 with the search `PROVIDORE` → 2 transactions, spend `$51.00`; switch to Month → the search is still applied.

### 3. Quick delete on a transaction row

- Each row on the Transactions page has a delete button next to the edit button. It opens the existing delete question, showing the description, date and amount, with **Cancel** and **Delete**.
- After deleting, the user is back on the same timeframe, filters and page.
- (assumed) On a phone the button is on each transaction's card, large enough to tap without opening the edit drawer by mistake.

**How you'd know it works:**
- In November 2026, press delete on the $2.00 `EXAMPLE CARAVAN PARK BRIGHTVALE` row and confirm → the row is gone, the list shows 5 transactions and spend `$91.35`, still in November 2026.
- Press delete, then **Cancel** → the row is still there.

### 4. Bulk changes on the Transactions page

- Each row has a checkbox, and the list's header has one that selects or clears every row on the current page.
- When every row on the page is selected and the list has more pages, the bar offers `Select all 312 matching transactions`. Pressing it selects every transaction in the current timeframe and filters, on all pages, and nothing outside them. Hidden transactions are never included.
- (assumed) Otherwise, a selection doesn't carry over to another page, timeframe or filter. Unticking any row after selecting all matching goes back to the rows ticked on the current page.
- With at least one row selected, a bar shows how many are selected (`3 selected`), with a category picker and **Apply**, **Delete**, and **Clear**.
- **Assign category** sets the chosen category on every selected transaction, as if the user had chosen it by hand on each one with "Just this once". It never creates or changes a learned rule, changes no other transactions, and offers no option to remember the choice.
- (assumed) Repayments have no category, so they are left unchanged and the message says so: `2 transactions moved to Shopping. 1 repayment skipped.`
- (assumed) As with a category chosen in the edit drawer, a selected transaction's `couldn't categorise` flag is cleared when it gets a category other than Other.
- **Delete** asks once for confirmation (`Delete 3 transactions? This can't be undone. Importing their statements again brings them back.`) and then deletes all of them, repayments included.
- (assumed) Each bulk change happens completely or not at all. Afterwards the user is on the same timeframe and filters, with nothing selected.
- (assumed) Checkboxes and the bar also work on a phone.

**How you'd know it works** (the Layout A fixture statement, imported into an empty database):
- In November 2026, select both `EXAMPLE PROVIDORE` rows, choose Groceries and **Apply** → both are Groceries, no learned rule exists, and both have left the Review page.
- Select the $15.00 refund, the $2.00 purchase and the $1,000.00 repayment, choose Shopping and **Apply** → the refund and purchase are Shopping, the repayment is unchanged, and the message is `2 transactions moved to Shopping. 1 repayment skipped.`
- Select the $13.00 and $38.00 rows, press **Delete** and confirm → both are gone and November 2026 spend is `$42.35`.
- Tick the header checkbox in November 2026 → `6 selected`. Press **Clear** → nothing is selected and the bar is gone.

With 60 `EXAMPLE CAFE` purchases of $5.50 spread over 2026, plus other transactions:
- Year 2026, search `EXAMPLE CAFE`, tick the header checkbox → `50 selected` and `Select all 60 matching transactions`. Press it → `60 selected`. Choose Eating Out & Takeaway and **Apply** → all 60 are Eating Out & Takeaway, on both pages, and no other transaction has changed.
- The same selection, then **Delete** → the question says `Delete 60 transactions?`; after confirming, all 60 are gone and every other transaction is still there.

### 5. Favicon

- Every page, including the login and create-account pages, has a favicon. (assumed) It is the app's existing brand mark, as shown beside "Spend Tracker" in the sidebar: the white symbol on the accent-coloured rounded square.
- (assumed) It is an SVG with a PNG or ICO fallback, plus a 180×180 icon for phone home screens, all served by the app itself.
- It stays recognisable at 16×16 pixels and on light and dark browser tabs.

**How you'd know it works:**
- Open `/login` while logged out → the page names a favicon, and requesting its address returns an image, not a redirect to `/login`.
- Open the dashboard → the browser tab shows the Spend Tracker mark next to the title.

## Compatibility

No breaking changes. Existing addresses, forms and the CSV export stay the same. No data migration is needed.

## Stack Changes

None. The new controls use the existing stack and styling (FastAPI, Jinja2, HTMX, Tailwind 4 + daisyUI 5, tokens from `factory/design/`), match the current pages in light and dark mode, and work on a phone. The existing security rules still apply: no inline scripts, no third-party origins, and CSRF protection on every change.

## Out of Scope

- (assumed) Continuous scrolling on the Transactions page, the hidden transactions view or the rules list.
- (assumed) Bulk changes to anything other than the category: date, amount, type, merchant name, note, or hiding.
- Learning rules from bulk category changes.
- (assumed) Changing the timeframe on the Dashboard or Insights.
- Undoing a delete.

## Environment

None.
