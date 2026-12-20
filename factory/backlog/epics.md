# Epics — Spend Tracker

Date: 2026-12-20

<!-- One "## E<n> — Title" heading per epic; task files name their epic by this ID. -->

## Overview

The skeleton already serves `/healthz` and an empty dashboard inside the designed frame, with migrations, security headers and the asset build. Milestone 1 builds on it in five epics, in this order:

1. **E1 Accounts and access (T001 to T003):** first-run account, login and sessions, settings and passwords. Everything after this sits behind login.
2. **E2 Statement import (T004 to T008):** the generic reader, the import preview and confirm, the transactions list, the column and totals checks, and duplicate detection. The riskiest work (the reader, T004) comes first among these.
3. **E3 Categories and rules (T009, T011):** categorisation with starter and learned rules, then category and rule management.
4. **E4 Dashboard and editing (T010, T012, T013):** the monthly dashboard, editing and deleting transactions, import history.
5. **E5 Running it in Docker (T014):** the image, compose file and README. It only needs login, so it can run any time after T002; it is last so the image ships the finished product.

Every acceptance test starts pending and is turned on (decorator deleted, nothing else) by the task named in the table. Tests that need several features are turned on by the last task they need. The shared driver `tests/support/site.py` has stub methods; each task implements the ones its tests call, and its docstring says which task owns it.

Milestones 2 and 3 are planned when M1 finishes; their tests are already written and listed below without a task.

## Acceptance Tests

Tests are in `tests/acceptance/`, one module per feature (`test_f01_login.py` and so on). IDs and paths are in `factory/backlog/acceptance.toml`.

| AT | What it checks | Task |
|---|---|---|
| AT-001 | Logged-out visit to `/dashboard` redirects to `/login` | T002 |
| AT-002 | Fresh install redirects to create-account; the page is 404 afterwards | T001 |
| AT-003 | GBP amounts show as pounds on dashboard and transactions | T010 |
| AT-004 | JPY amounts have no decimals | T006 |
| AT-005 | Changing currency never changes stored amounts | T006 |
| AT-006 | Date format follows the currency until set by hand (browser) | T001 |
| AT-007 | Dates are shown in the chosen date format | T006 |
| AT-008 | A short password is refused | T001 |
| AT-009 | A mismatched confirmation is refused | T001 |
| AT-010 | Correct login lands on the dashboard | T002 |
| AT-011 | Wrong username or password gives one message | T002 |
| AT-012 | Five failed logins lock login for fifteen minutes | T002 |
| AT-013 | Change password needs the current password | T003 |
| AT-014 | Changing the password logs out other sessions | T003 |
| AT-015 | Forgotten-password help page shows the reset command | T003 |
| AT-016 | `reset-password` sets a new password, keeps data, clears lockout | T006 |
| AT-017 | `reset-password` refuses mismatched passwords | T003 |
| AT-018 | `reset-password` refuses short passwords | T003 |
| AT-019 | Layout A example (7 transactions, November spend $93.35) | T010 |
| AT-020 | Layout B example | T005 |
| AT-021 | Layout C example | T005 |
| AT-022 | A foreign-currency amount on a line is ignored | T005 |
| AT-023 | Numeric dates read month-first for a MM/DD/YYYY user | T005 |
| AT-024 | Numeric dates read day-first for a DD/MM/YYYY user | T005 |
| AT-025 | A date-column correction is remembered for the layout | T007 |
| AT-026 | A statement totals mismatch warns but can still be imported | T007 |
| AT-027 | A PDF with no transaction lines saves nothing | T006 |
| AT-028 | An image-only PDF saves nothing | T006 |
| AT-029 | Twelve statements are previewed and imported together | T006 |
| AT-030 | Importing the same statement twice adds nothing | T008 |
| AT-031 | Identical same-day purchases are both kept | T008 |
| AT-032 | A starter rule categorises a known merchant | T009 |
| AT-033 | A learned rule applies next month | T009 |
| AT-034 | Teaching one merchant categorises the rest of the import | T009 |
| AT-035 | "Just this once" creates no rule | T009 |
| AT-036 | A learned rule overrides a starter rule | T009 |
| AT-037 | Learned rules survive a restart | T009 |
| AT-038 | A fresh install lists the 13 default categories | T009 |
| AT-039 | An added category is available everywhere | T011 |
| AT-040 | Category names are unique ignoring case | T011 |
| AT-041 | Renaming a category renames it everywhere | T011 |
| AT-042 | Deleting a category moves its transactions and rules | T011 |
| AT-043 | Other cannot be deleted or renamed | T011 |
| AT-044 | January 2024 totals by calendar month, repayments excluded | T010 |
| AT-045 | Editing date and amount moves spend between months | T012 |
| AT-046 | Re-import after editing finds duplicates and keeps edits | T012 |
| AT-047 | Renaming a merchant renames past and future transactions | T012 |
| AT-048 | "Just this transaction" renames only one | T012 |
| AT-049 | Deleting a transaction removes it from totals | T012 |
| AT-050 | Deleting an import removes its transactions but keeps rules | T013 |
| AT-051 | `docker compose up` shows the create-account page | T014 |
| AT-052 | Data survives `docker compose down` and `up` | T014 |
| AT-053 | The app does not run as root | T014 |
| AT-054 to AT-060 | Feature 5: anomaly flags and the review page | M2 (not yet planned) |
| AT-061 to AT-072 | Feature 7: insights, budgets, ranking, dismissing | M2 (not yet planned) |
| AT-073 to AT-081 | Feature 10: version bump, release workflow, version shown | M3 (not yet planned) |

## E1 — Accounts and access

Goal: a person can create the account, log in and out, change their settings and password, and recover a forgotten password. All other routes are behind login.

Tasks: T001 (create account and CSRF), T002 (login, sessions, lockout, auth gate), T003 (Settings, change password, forgotten password, `reset-password`).

## E2 — Statement import

Goal: upload statement PDFs, read them with the generic reader, preview and correct them, skip duplicates, and save them, with the transactions list to see the result.

Tasks: T004 (statement reader), T005 (import upload, preview and confirm), T006 (transactions list, currency and date display), T007 (column check, statement layouts, totals check), T008 (duplicate detection).

## E3 — Categories and rules

Goal: every transaction gets a merchant name and a category; the app learns the user's merchants; the user manages categories and rules.

Tasks: T009 (merchant names, starter and learned rules, the edit drawer's category change, Categories & Rules page), T011 (add, rename, delete and reorder categories; manage rules and aliases).

## E4 — Dashboard and editing

Goal: see spending by calendar month with charts, and fix or undo what was imported.

Tasks: T010 (monthly dashboard), T012 (edit and delete transactions, merchant aliases), T013 (import history, delete an import, CSV export).

## E5 — Running it in Docker

Goal: `docker compose up -d` runs the app as a non-root user with its data on a volume, and the README explains how to run, back up and upgrade it.

Tasks: T014.
