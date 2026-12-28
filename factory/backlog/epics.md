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

Milestone 2 (planned when M1 finished, 2026-12-21) adds three epics, E6 to E8, with tasks T015 to T027; the tests are listed below. Milestone 3 (planned when M2 finished, 2026-12-21) adds E9 and E10 with tasks T028 to T034.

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
| AT-054 | An amount over 3x the category median is flagged | T018 |
| AT-055 | A recurring payment price change is flagged | T019 |
| AT-056 | An uncategorised transaction is flagged | T016 |
| AT-057 | A note and Reviewed remove it from the list | T017 |
| AT-058 | A bulk import of a past year flags only uncategorised transactions | T018 |
| AT-059 | A new merchant over $150 is flagged once history exists | T018 |
| AT-060 | Teaching a merchant clears its flags | T017 |
| AT-061 | Category creep | T021 |
| AT-062 | Subscriptions audit lists recurring payments with totals | T022 |
| AT-063 | Several recurring payments in one category are called out | T022 |
| AT-064 | Price rise on a recurring payment | T022 |
| AT-065 | Frequent small purchases | T021 |
| AT-066 | Fees and interest with the pay-in-full tip | T020 |
| AT-067 | Under three months of data limits the recommendations | T020 |
| AT-068 | An over-budget category is highlighted | T023 |
| AT-069 | Suggest budgets proposes 10% below the 3-month average | T023 |
| AT-070 | Recommendations are ranked by annual saving with a total | T022 |
| AT-071 | A dismissed subscription returns only when its price changes | T024 |
| AT-072 | Insights show amounts in the account currency | T020 |
| AT-073 | Minor bump 1.2.0 to 1.3.0 | T028 |
| AT-074 | Patch bump 1.3.0 to 1.3.1 | T028 |
| AT-075 | Major bump 1.3.0 to 2.0.0 | T028 |
| AT-076 | The bump rewrites the version in `pyproject.toml` | T028 |
| AT-077 | Pushing to `main` does not release | T029 |
| AT-078 | Failing tests stop the release | T029 |
| AT-079 | The workflow tags, publishes and creates the release | T029 |
| AT-080 | Footer and Settings show the running version | T030 |
| AT-081 | Upgrading keeps all transactions | T030 |
| AT-082 | A merchant with several open transactions is one group card | T035 |
| AT-083 | "Just this once" on a group reviews every row without a rule | T035 |
| AT-084 | Choosing a category on a group teaches the merchant | T035 |
| AT-085 | A group keeps each row's reasons and saves the note on all | T035 |
| AT-086 | Mark reviewed keeps differing categories | T035 |
| AT-087 | Grouped by merchant name; refunds subtracted from the total | T035 |
| AT-088 | A page counts cards and never splits a group | T035 |
| AT-089 | Undo puts the whole group back | T036 |
| AT-090 | `spend-tracker serve` listens on 7736 by default | T037 |
| AT-091 | `--port` overrides the default | T037 |
| AT-092 | `docker compose up -d` publishes 7736 and nothing on 8000 | T037 |
| AT-093 | The image's health check passes on 7736 | T037 |
| AT-094 | No use of port 8000 remains in shipped files | T037 |
| AT-095 | README and `RELEASING.md` no longer say the repository is private | T037 |
| AT-096 | The install runs the app as a non-root service | T038 |
| AT-097 | The release version is shown; program and data are apart; no Docker | T038 |
| AT-098 | The app comes back with its data after a restart | T038 |
| AT-099 | `spend-tracker reset-password` works as root | T038 |
| AT-100 | A failed install stops without a URL | T038 |
| AT-101 | Repository-specific code is one marked block | T038 |
| AT-102 | Update installs the newer release, keeps data and settings, backs up | T039 |
| AT-103 | Update on the latest release changes nothing | T039 |
| AT-104 | Only the most recent backup is kept | T039 |
| AT-105 | A failed build leaves the old version running | T039 |
| AT-106 | A release that fails to start is rolled back with its database | T039 |
| AT-107 | The README gives the install command | T039 |
| AT-108 | The README explains running on Proxmox | T039 |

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

## E6 — Anomalous payment review

Goal: after each import the app flags unusual transactions, and the user reviews them: sets the category (teaching the merchant), adds a note and marks them reviewed. Covers Feature 5.

Tasks: T016 (flags, uncategorised check, Review page, nav badge), T017 (review actions, dashboard callout, teaching clears flags), T018 (unusual amount and new merchant checks with the 3-month history rule), T019 (recurring price-change check and the shared recurrence helpers).

## E7 — Insights and budgets

Goal: a ranked, explainable list of ways to cut spending with estimated annual savings, optional budgets, and the top three on the dashboard. Covers Feature 7.

Tasks: T020 (Insights page, ranking, fees and interest, money wording), T021 (category creep, frequent small purchases, biggest risers), T022 (subscriptions audit, price rises, ranked page), T023 (budgets and suggested budgets), T024 (dismiss, dashboard top three, dashboard polish).

## E8 — Hardening from Milestone 1

Goal: clear the M1 follow-ups that matter, mostly security and correctness, without changing behaviour the acceptance tests freeze.

Tasks: T015 (rule, merchant and search matching), T025 (request limits, set-up robustness, caching headers), T026 (reader and correction edge cases), T027 (Docker defaults and README).

## E9 — Versioning and releases

Goal: the maintainer can cut a semantic-version release from GitHub Actions that publishes the Docker image to GHCR and creates a GitHub Release, and the running version is visible in the app. Covers Feature 10. The factory writes the workflow and checks it structurally; it never runs a release.

Tasks: T028 (version bump script), T029 (release workflow, RELEASING.md, CHANGELOG.md), T030 (running version shown, upgrades keep data), T031 (release-ready image, compose file and README; T027 follow-ups).

## E10 — Hardening from Milestone 2

Goal: clear the M2 follow-ups that matter before the first public release, without changing behaviour the acceptance tests freeze.

Tasks: T032 (public repository hygiene), T033 (review and insights tidy-up), T034 (budget and dismiss form hardening, request edge cases).

## E11 — Review by merchant

Goal: a merchant's flagged, unreviewed transactions are reviewed together on one card, and Undo puts them all back. Changes Feature 5 (increment 2).

Tasks: T035 (group cards, paging by card, group save, in-place updates), T036 (group Undo).

## E12 — Port and public repository

Goal: the app is reached on port 7736, and the docs no longer describe a private repository (increment 3).

Tasks: T037.

## E13 — Proxmox installer

Goal: one command installs Spend Tracker in a Proxmox LXC container, and updating it falls back to the previous version if anything fails (increment 3, ADR-010).

Tasks: T038 (install), T039 (update with fallback, README).

## E14 — Hide transactions

Goal: a transaction can be hidden rather than deleted: counted nowhere, still a duplicate on re-import, and reversible (increment 4, ADR-011). AT-109 to AT-128; see `factory/increments/4/plan.md`.

Tasks: T040 (hidden state, exclusion everywhere, Hide in the edit drawer), T041 (Hide, Hide all and Undo on Review), T042 (Show hidden and Unhide).

## E15 — Continuous reviewing

Goal: Review is one list that loads as the user scrolls, and its cards can delete (increment 5, ADR-012). AT-129 to AT-139; see `factory/increments/5/plan.md`.

Tasks: T043 (continuous list), T044 (Delete on the cards).

## E16 — Timeframes and bulk changes

Goal: the Transactions page shows any timeframe, and rows are deleted directly or changed in bulk (increment 5, ADR-013). AT-140 to AT-155.

Tasks: T045 (timeframes), T046 (selection and bulk category), T047 (row delete and bulk delete).

## E17 — Small fixes

Goal: a favicon on every page and no stray caption on the dashboard (increment 5, ADR-005). AT-156 and AT-157.

Tasks: T048.

## E18 — Reporting

Goal: a Reporting page for any timeframe and category, with the "Spend over time" chart moved to it from the Dashboard and reports on where the money went (increment 6, ADR-014). AT-158 to AT-182; see `factory/increments/6/plan.md`.

Tasks: T049 (shared timeframe code), T050 (page, timeframe, comparison, category, navigation), T051 (chart and Dashboard), T052 (breakdown), T053 (merchants, what changed, biggest purchases).

## E19 — Category increases

Goal: an Insights category increase shows the previous months and the merchants behind it (increment 6, ADR-014). AT-183 to AT-186.

Tasks: T054.

## E20 — Versioned static files

Goal: every static address carries the running version, so an upgrade is never mixed with the previous version's files, and a chart that draws no bars fails a test (increment 7, ADR-015). AT-187 to AT-191; see `factory/increments/7/plan.md`.

Tasks: T055.

## E21 — Regular spending

Goal: Reporting's panel lists changes at regular merchants only (increment 7, ADR-016). AT-192 to AT-198.

Tasks: T056.
