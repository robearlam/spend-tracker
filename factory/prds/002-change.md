# Change PRD — Spend Tracker: group review cards by merchant

## Goal

On the Review page, when several flagged, unreviewed transactions share the same merchant, the user should only have to choose a category (and mark reviewed) once. Today each transaction is its own card, so a statement with many rows from one unrecognised merchant means repeating the same choice card after card. Grouping exists only while reviewing: everywhere else, transactions are still shown individually, by date, as they are today.

## Changes to Existing Features

### Feature 5 (Anomalous payment review): the review list

**Today:** the Review page shows one card per flagged, unreviewed transaction. Choosing a new category on one card creates a learned rule (unless "Just this once" is ticked), and the other unreviewed, still-uncategorised transactions of that merchant are re-categorised and leave the list (Feature 4). Siblings are left behind when the user ticks "Just this once", when they only press **Mark reviewed** (no category change), or when the siblings were flagged for a reason other than `couldn't categorise`.

**New:** a merchant with 2 or more flagged, unreviewed transactions is shown as one group card (New Features, 1) instead of one card per transaction. A merchant with only one keeps today's single card, unchanged.

- (assumed) Ordering: group cards and single cards are sorted together by their newest transaction's date, newest first.
- (assumed) Pagination counts cards (a group is one card), and a group is never split across pages.
- The unreviewed count (Review badge in the navigation, dashboard callout) still counts **transactions**, not cards, as it does today.

Example: three open `EXAMPLE BAKERY` transactions and one open `JOES BARBERS` transaction → today 4 cards; now 2 cards. The badge shows 4 in both cases.

**Acceptance tests affected:** none should change. AT-054 to AT-060 (Feature 5) must keep passing unedited. In particular AT-060 (three `EXAMPLE BAKERY` rows plus one barber: badge 4, categorising the bakery leaves only `SQ *JOES BARBERS HILLTON`) must still hold. Single-transaction cards keep today's markup and form, which is how the existing tests find and drive them.

**Other tests affected:** integration tests in `tests/integration/test_review_routes.py` that expect several cards for one merchant (e.g. `test_the_reload_note_on_page_one_points_at_page_one`, which fills a page with 50 `ACME WIDGETS PTY` cards) may be updated to match the grouping described here.

## New Features

### 1. Group card on the Review page

All of a merchant's flagged, unreviewed transactions are grouped, whatever they were flagged for. The merchant is the normalised **merchant name** from Feature 4, so `SQ *JOES BARBERS HILLTON` and `SQ *JOES BARBERS NORTHTOWN` are both `JOES BARBERS`.

**What the card shows:**
- The merchant name, the number of transactions (`3 transactions`) and their total amount.
- Each transaction's date, description as printed, amount and its own reason chips.
- One category picker, one note field, one "Just this once" option and one **Mark reviewed** button.

**What it does:** the controls act on **every transaction in the group**.
- Choosing a category sets it on every transaction in the group, marks them all reviewed, and they leave the list together. As today, this also creates a learned rule for the merchant.
- "Just this once" sets the category on every transaction in the group but creates no rule.
- A note is saved on every transaction in the group.
- **Mark reviewed** marks every transaction in the group reviewed.
- (assumed) If the group's transactions currently have different categories, the picker starts on `Keep current categories`; pressing **Mark reviewed** without choosing a category leaves each one's category as it is.
- (assumed) The **Undo** link on the "Marked reviewed" toast puts the whole group back in the review list. As today, undo doesn't revert categories or rules.

**After review:** nothing about the group is kept. The transactions appear as individual rows by date in the transactions list and everywhere else, exactly as today.

**How you'd know it works:**
- One import contains `EXAMPLE BAKERY HILLTON` 4.50 (02/11), 6.20 (09/11), 3.80 (16/11), all uncategorised, plus `SQ *JOES BARBERS HILLTON` 18.00 (17/11) → Review shows a `JOES BARBERS` single card, then an `EXAMPLE BAKERY` group card with `3 transactions`, total `$14.50`, listing the three rows. The badge shows 4.
- On that group card, the user picks Eating Out & Takeaway with "Just this once" ticked and presses **Mark reviewed** → all three rows are Eating Out & Takeaway and reviewed, no rule is created, the group card leaves, and the badge shows 1.
- The same, without "Just this once" → the same result, plus a learned rule `EXAMPLE BAKERY → Eating Out & Takeaway`.
- After either, the November transactions list shows the three bakery purchases as three separate rows, on 02/11, 09/11 and 16/11.
- The database already holds more than 3 months of history, with nothing from `ACME WIDGETS`. An import adds two `ACME WIDGETS PTY` rows: 400.00 on 03/11, flagged `couldn't categorise` and `new merchant over $150`, and 45.00 on 10/11, flagged `couldn't categorise` only → one group card listing both rows, each with its own reason chips. The user adds the note `gate hardware` and presses **Mark reviewed** → both rows are reviewed and both carry the note.

## Compatibility

No breaking changes. The existing single-card route and form keep working. No data migration: grouping is worked out when the page is shown, from the merchant names already stored.

## Stack Changes

None. The group card uses the existing stack and styling (Tailwind 4 + daisyUI 5, tokens from `factory/design/`), matching the current review card's look.

## Out of Scope

- Grouping anywhere other than the Review page (transactions list, import preview, dashboard).
- Splitting a group so different transactions get different categories in one go (to do that, the user edits the transaction from the transactions list).
- Changing how merchant names are derived.
- Changing which transactions are flagged.

## Environment

None.
