# Change Intake — Increment 5

PRD: factory/prds/005-change.md
Date: 2026-12-24

## Summary <!-- required -->

Make everyday tidying quicker. The Review page becomes one continuously loading list, and its cards gain **Delete** (group cards also **Delete all** and a **Delete** on each row), each with a confirmation. The Transactions page's month picker becomes a timeframe picker (Week, Month, Year, All time, Custom range), each row gains a quick delete button and a checkbox, and selected rows (or every transaction matching the timeframe and filters) can be given a category or deleted together. The stray caption over the dashboard's "Spend over time" chart is removed and the app gets a favicon. No data migration and no stack change.

## Behaviour Changes <!-- required -->

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| Feature 5: "the first 50 cards are shown, and the next 50 are added below as the user nears the end of the list, until every card is loaded. The range and the Previous / Next buttons are gone." | None | Nothing superseded. AT-088 stays unedited: each load is 50 cards and carries a `rel="next"` link to the next. New tests cover loading, the failure message and no skipped or repeated cards. |
| Feature 5: "cards also have **Delete** (New Features, 1). **Mark reviewed** and **Hide** are unchanged." | None | Nothing superseded. AT-054 to AT-060, AT-082 to AT-089 and AT-119 to AT-123 stay unedited. New tests cover Delete and Delete all. |
| Feature 6: "the user chooses the timeframe (New Features, 2)", replacing the Transactions page's month picker. "existing `/transactions?month=2026-11` and `/transactions?month=all` addresses show what they show today." | None | Nothing superseded. The month addresses keep working. New tests cover the timeframes. |
| Feature 8: "each row also has a delete button (New Features, 3) and a checkbox for bulk changes (New Features, 4). The edit drawer, including its own Delete and Hide, is unchanged." | None | Nothing superseded. AT-045 to AT-050 and AT-109 stay unedited. New tests cover row delete and bulk changes. |
| Feature 6: "that text no longer appears on the page. The chart, its `Spend over time` heading, its legend and its data are unchanged." | None | Nothing superseded. No acceptance test reads the caption. |

No acceptance test is superseded in this increment, as the PRD says ("None should change; all must pass unedited"). This was checked against the tests and the shared driver `tests/support/site.py`, which follows `rel="next"` links and finds forms by their exact `action`.

The PRD also names integration tests that may be updated: the Review page's range, Previous / Next and `review-pager` checks (`test_review_routes.py`, `test_review_group_routes.py`, `test_review_hide_routes.py`) and the Transactions month picker checks (`test_transactions_routes.py`).

## New Behaviour <!-- required -->

- **Delete from Review.** **Delete** on a single card and on each group row, **Delete all** on a group. Each confirms first (the existing delete question for one; `Delete all N transactions from <merchant>?` for a group). Permanent, no Undo, no learned rule; toast `Deleted · <description>, <amount>`. The unreviewed count falls, and a group left with one becomes a single card. Re-importing brings the transaction back.
- **Continuous Review list.** Loading indicator; `Couldn't load more` with **Try again**; an ordinary `rel="next"` link that works without JavaScript; `/review?page=N` still works; the `To review` count covers everything unreviewed.
- **Timeframes.** Week (Monday to Sunday), Month (default), Year, All time, Custom range (inclusive From and To, both required, with the end-before-start error and `No transactions in this timeframe`). Arrows for Week, Month and Year, stopping at the first and last period with data. Filters, count and spend apply to the whole timeframe; the timeframe is in the address; pages of 50 remain.
- **Row delete.** A delete button on each row and phone card, using the existing delete question, returning to the same timeframe, filters and page.
- **Bulk changes.** Row and header checkboxes; `Select all N matching transactions`; a bar with the count, category picker, **Apply**, **Delete** and **Clear**. Category changes act like "Just this once" and skip repayments with a message; Delete confirms once and includes repayments. Each is all or nothing. Hidden transactions are never included.
- **Favicon** on every page including login and create-account: SVG, PNG or ICO fallback and a 180×180 icon, served by the app without a login.
- **Needed to support it.** New CSRF-protected delete routes for Review and bulk routes for Transactions; date-range logic for weeks, years and custom ranges; JavaScript for loading and selection in the static script; icon files that are packaged in the Docker image and Proxmox install; an ADR amending ADR-009 (paged cards) and covering the new loading; `CHANGELOG.md` entry. No new Alembic revision.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f05_review_groups.py` — `/review`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/transactions`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/login`: design keeps it working
- `tests/acceptance/test_f06_hidden_view.py` — `/transactions`: design keeps it working
- `tests/acceptance/test_f06_hidden_view.py` — `/transactions/hidden`: design keeps it working
- `tests/acceptance/test_f06_hidden_not_counted.py` — `/transactions/{id}/edit`: design keeps it working
- `tests/acceptance/test_f08_editing.py` — `delete_transaction`: design keeps it working
- `tests/acceptance/test_f09_docker.py` — `/login`: design keeps it working
- `tests/acceptance/test_f09_docker.py` — `/setup`: design keeps it working
- `tests/acceptance/test_f09_port.py` — `/setup`: design keeps it working
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f11_proxmox_install.py` — `/setup`: design keeps it working

No acceptance test file has an inline stand-in or subclass of these. Most reach the pages through the driver `tests/support/site.py`, so the design must also keep what the driver relies on:

- `rel="next"` on the Review and Transactions pages, leading to the rest of the list, and only there as the first `rel="next"` on the page.
- The exact actions `/review/{id}`, `/review/group`, `/review/hide`, `/transactions/{id}/edit`, `/delete`, `/hide` and `/unhide`. New delete and bulk forms use other actions.
- A card's save form stays the source of the first `csrf_token` and of the `category_id` options.
- The select named `category` on Transactions is only the filter. The bulk bar's picker needs another name, or `site.transactions(category=…)` reads the wrong options.
- The test ids `review-card`, `review-group`, `review-group-row`, `tx-row` and `summary`, and their `data-id` and `data-kind` attributes.

## Conflicts <!-- required -->

1. **Page links against "never skipped".** The PRD assumes each load links to `/review?page=2`, and also requires that reviewing, hiding or deleting before scrolling never skips or repeats a card. A plain page offset cannot do both, since cards that leave shift later ones into page 1. Reading: the no-skip rule wins. `/review?page=N` keeps its present meaning when typed or bookmarked, and the scroll and no-JavaScript link may carry an extra marker of where the loaded list ends.
2. **The "Reload the page for the next payments" note.** When a save empties the page it points to more cards. The PRD removes the range and buttons but does not mention it. Reading: keep it where nothing else can bring the next cards (for example without a working next load); where continuous loading can, loading the next cards serves its purpose. It must never reload or move the user by itself.
3. **The month carried by the menu.** Today the menu links keep the chosen month (`/transactions?month=…`) across Dashboard, Transactions and Insights. The PRD says "Month is the default each time the page is opened from the menu". Reading: keep the carried month, which opens the Month view. From a week, year, all-time or custom view the menu opens the Month view without carrying that timeframe.
4. **Empty-timeframe wording.** A month with no rows says `No transactions in November 2026` today, and filtered lists say `No transactions match`. The PRD gives `No transactions in this timeframe` for a custom range. Reading: keep both existing messages; use the PRD's words for an unfiltered empty custom range, and for an empty week or year.
5. **"All months" against "All time".** `/transactions?month=all` is labelled `All months` today, and the new choice is **All time**. Reading: the address lists exactly what it did; it is the All time view and takes that label, since the label belongs to the replaced picker.

## Assumptions <!-- required -->

- The PRD's `(assumed)` items are accepted as written.
- Delete, row delete and bulk changes work without JavaScript through plain forms and confirmation pages, as the app's other actions do. The header checkbox, selection count and "select all matching" may need JavaScript, but Apply and Delete still act on ticked rows without it.
- Bulk category: a selected transaction that already has the chosen category is left as it is, as saving the drawer unchanged does, but counts in the "moved" message. A bulk change does not mark anything reviewed; a transaction leaves Review only when no reason remains.
- A bulk request naming a transaction that is gone or hidden changes nothing and says so (atomic, ADR-011).
- "Select all matching" is applied on the server to the timeframe and filters, not to a list of ids.
- After a delete or bulk change empties the last page, the user lands on the new last page of the same timeframe and filters.
- Custom range uses the browser's date inputs, as the edit drawer does, so their display follows the browser rather than the account's date format.
- The dashboard's and Insights' month links to Transactions are unchanged.
- "Every page" for the favicon means the app's templated pages, not the bare 403 and 413 error pages.
- `factory/packs/` does not exist, so no pack needs apply.

## Risks <!-- required -->

- **Loading while cards change.** A group is ordered by its newest member, so deleting or hiding that row moves the group later, where it could load a second time; a group that becomes a single card also changes its element id. Architecture must define the load position and how repeats are prevented.
- **Saves across several loads.** Card saves refresh only the cards of the one page they came from, and then decide between an empty state and a reload note per page. Teaching a merchant can now change cards from other loads on screen, and these rules must cover the whole loaded list.
- **Unit tests not named by the PRD.** Unit tests of the review and transactions services use page numbers and the month picker (`test_review_service.py`, `test_review_groups.py`, `test_transactions_service.py`). Keeping those interfaces, or changing them with their tests, is a design choice the PRD's integration-test list does not cover.
- **Bulk delete is irreversible** and can cover every transaction. The count in the question and the set deleted can differ if an import happens in between.
- **Phone layout.** The whole transaction card currently opens the edit drawer, so the checkbox and delete button must sit above that tap area without overlapping it.
- **No mockups** for the Delete buttons, timeframe picker, checkboxes or bulk bar; they follow the design standard and existing components.
- **Icon files.** PNG or ICO files are binary; they must be produced without a new runtime dependency and be included in the built package.
- **Performance.** Year and All time summaries and bulk changes over thousands of rows must stay quick at about 20,000 transactions.
