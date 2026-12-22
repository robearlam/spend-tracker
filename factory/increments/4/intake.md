# Change Intake — Increment 4

PRD: factory/prds/004-import-fixes.md
Date: 2026-12-22

## Summary <!-- required -->

Let the user hide a transaction instead of deleting it. Review cards get a one-press **Hide** (group cards also get **Hide all** and a **Hide** on each row) with an Undo toast, and the edit drawer gets **Hide** beside Delete. A hidden transaction is left out of every list, total, chart, check and export, but still counts for duplicate detection, stays part of its import, and follows category, merchant and rule changes. A **Show hidden** view on the transactions list lists all hidden transactions, each with **Unhide**. The database gains a migration that records the hidden state; every existing transaction starts as not hidden. No new dependency or stack change.

## Behaviour Changes <!-- required -->

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| Feature 5: "single cards and group cards also have **Hide** (New Features, 1). Everything else on the cards, including their existing forms and routes, stays as it is." | None | Nothing superseded. AT-054 to AT-060 and AT-082 to AT-089 stay unedited. New tests cover Hide, Hide all and Undo. |
| Feature 8: "(assumed) it also offers **Hide**, so transactions that were never flagged for review can be hidden too. **Delete** is unchanged" | None | Nothing superseded. AT-045 to AT-050 stay unedited. New tests cover Hide in the drawer. |
| Feature 6: "hidden transactions are left out, and (assumed) the list has a **Show hidden** link that opens a view of only the hidden ones" | None | Nothing superseded. With nothing hidden the list shows what it does today. New tests cover the hidden view and Unhide. |

No acceptance test is superseded in this increment. This was checked against the tests and the shared driver `tests/support/site.py`: they find review forms by their exact `action` (`/review/{id}` and `/review/group`), so separate Hide forms with other actions do not disturb them.

## New Behaviour <!-- required -->

- **Hide from Review.** One press, no confirmation. The card leaves and the unreviewed count falls by one (by the group's size for **Hide all**). A group left with one transaction becomes a single card. A toast `Hidden · <description>, <amount>` has an **Undo** that unhides exactly what was just hidden. Category, note, reviewed state and rules are untouched.
- **Hide from the edit drawer.** The transaction leaves the transactions list.
- **Not counted anywhere:** the transactions list, its counts, spend and months; the dashboard (totals, comparisons, averages, charts, top merchants, latest month); insights, budget spending and Suggest budgets; the Review page and unreviewed count; checks on later imports (category medians, first payment to a merchant, recurring payments, the 3 months of history); the spend on the import-done page; the CSV export.
- **Still counted:** duplicate detection; the saved `imported` and `duplicates` counts; deleting an import (deletes hidden ones too, and the question counts them); category moves, merchant renames and learned rules, with the counts in their questions. Hiding and unhiding do not re-run review checks.
- **Show hidden.** All hidden transactions from every month, newest first, with date, description, category and amount; available even when everything is hidden; `No hidden transactions` when none are. Each row has a one-press **Unhide**. An unhidden transaction counts again, and returns to Review if it is still unreviewed and still has a reason.
- **Needed to support it.** A new Alembic revision (after `0010`) for the hidden state; new CSRF-protected hide and unhide routes; an ADR that records how hidden rows are excluded and amends ADR-009 (which keeps the single card's markup unchanged); Hide controls and the hidden view in the current styling, working on a phone and without JavaScript; `CHANGELOG.md` entry.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f05_review_groups.py` — `/review`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/transactions`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working

The acceptance test files import only `spend_tracker.cli.main` and `spend_tracker.version.get_version` from the app, and neither changes. They reach everything else over HTTP, mostly through `tests/support/site.py`, so there are no inline stand-ins or subclasses. AT-081 (upgrade keeps all transactions) restarts on current data and is not affected by the new column.

## Conflicts <!-- required -->

1. **Counts on Categories & Rules.** The page shows a transaction count per category and a match count per learned rule. The PRD lists neither as "not counted" nor as "still there"; it only says the counts in the change and delete questions include hidden ones. Reading: keep today's behaviour, so the page counts every stored transaction, hidden included, and agrees with those questions.
2. **"Export all transactions as CSV".** The PRD says hidden transactions are not in the export, while Feature 1's Settings button and the PRD's backup line call it an export of all transactions. Reading: follow the explicit statement and leave hidden ones out; keep the button and columns as they are. The database file remains the complete backup.
3. **Import-done page beyond spend.** The PRD names only the spend. That page also shows repayments and review-flag figures and can be opened again after hiding. Reading: the saved imported and duplicate counts stay as they are; money and review figures worked out from transactions leave hidden ones out.

## Assumptions <!-- required -->

- The PRD's `(assumed)` items are accepted as written.
- A hidden transaction's edit, revert, delete and review-save addresses answer as if it did not exist (404), so a stale page cannot change it; a stale group save acts only on the members still visible. Changes made by category, rename and rule operations still apply.
- Hide in the edit drawer discards unsaved typing and returns to where the drawer was opened from, as Delete does, with no toast or Undo (the PRD gives the toast only for the Review page). Unhiding is through **Show hidden**.
- The Undo link exists where today's review toast does (with JavaScript). Without it, Hide is a plain form post and unhiding is through **Show hidden**.
- **Show hidden** ignores the list's month, search, category and type filters, is paged like the list, and is not added to the dashboard's transaction list. The link is shown even when none are hidden.
- With every transaction hidden, the dashboard, transactions list and insights show their existing no-data states, with **Show hidden** still reachable.
- Merchant rename questions and "re-categorise past transactions" counts include hidden transactions, as the PRD says for those questions.
- `factory/packs/` does not exist, so no pack needs apply.

## Risks <!-- required -->

- **A missed query.** Exclusion has to be applied in the list, dashboard, insights, budget, flag, review, import-done and export queries, while duplicate, rename, rule and import-deletion queries must keep hidden rows. One omission gives wrong totals without any error. Architecture should decide this in one place, and tests should cover each item in both lists.
- **No mockups.** `factory/design/` shows no Hide button, toast or hidden view, so their layout follows the design standard and existing components, especially on a phone.
- **Accidental hiding.** One press with no confirmation; from the edit drawer there is no Undo, only **Show hidden**.
- **Group cards.** Per-row Hide inside a group needs its own forms outside the group's form (forms cannot nest), and in-place updates must handle a group shrinking to a single card (ADR-009).
- **Migration.** It runs on start-up. An older version run against the migrated database would count hidden rows again or fail to start; the Proxmox update's database restore covers its rollback.
- **Performance.** The extra condition must keep the dashboard under 1 second with about 20,000 transactions.
