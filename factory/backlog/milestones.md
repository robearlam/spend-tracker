# Milestones — Spend Tracker

Date: 2026-12-20

Taken from the PRD's Delivery Milestones, unchanged. Each milestone ends with a usable product, and its exit criteria are the acceptance tests listed (`factory/backlog/acceptance.toml`).

## M1 — Import and see it

**Goal:** a person can run Spend Tracker in Docker, create their account, import credit card statement PDFs, correct the preview, and see their categorised monthly spending. They can fix a transaction or undo a whole import, and teach the app their merchants.

**PRD features:** 1 (login, account, currency and date format, passwords), 2 (statement import), 3 (duplicates), 4 (categories and rules), 6 (dashboard), 8 (editing and import history), 9 (Docker).

**Exit criteria:** AT-001 to AT-053 are enabled and passing (Docker tests AT-051 to AT-053 run where Docker is available, and CI runs them). The reader's check against the maintainer's local reference statement is reported at the checkpoint.

**Scope notes (from intake):** the dashboard and import pages leave out what belongs to later milestones: the unreviewed count and review callout, budgets and the top-3 recommendations (M2). Uncategorised transactions sit in Other and can be categorised from the transactions list. Hook points for the M2 widgets are left in the templates.

**Size:** large (14 tasks).

## M2 — Anomalies and insights

**Goal:** after each import the app flags unusual payments for review, and an Insights page shows ranked, saving-estimated recommendations with budgets.

**PRD features:** 5 (anomalous payment review), 7 (spending reduction insights, budgets).

**Exit criteria:** AT-054 to AT-072 enabled and passing.

**Scope notes (from the M1 review, 2026-12-21):** planned as 13 tasks, T015 to T027: E6 anomaly review (T016 to T019), E7 insights and budgets (T020 to T024), and E8 hardening of M1 follow-ups (T015, T025 to T027). The Review nav badge, dashboard review callout, budgets stat card and top-3 recommendations that M1 left as template slots are filled here.

**Size:** large (13 tasks; the roadmap's first estimate was about 6, because Features 5 and 7 each split into several half-day slices and M1 left four worthwhile hardening tasks).

## M3 — Release it

**Goal:** the maintainer can cut a semantic-version release from GitHub Actions that publishes the Docker image to GHCR and creates a GitHub Release. The running version is visible in the app.

**PRD features:** 10 (versioning and GitHub releases).

**Exit criteria:** AT-073 to AT-081 enabled and passing. The workflow is checked structurally; the factory never runs a release.

**Scope notes (from the M2 review, 2026-12-21):** planned as 7 tasks, T028 to T034: E9 releases (T028 bump script, T029 workflow and release docs, T030 version shown and upgrades, T031 release-ready image and README) and E10 hardening of M2 follow-ups (T032 to T034). T032 to T034 are independent of E9 and can run in any order after it.

**Size:** small to medium (7 tasks; the roadmap's first estimate was about 3, because the M2 follow-ups and the T027 Docker follow-ups are worth clearing before a public release).

## M4 — Review by merchant

**Goal:** on the Review page a merchant with two or more flagged, unreviewed transactions is one card, so its category is chosen and reviewed once (increment 2, `factory/prds/002-change.md`).

**PRD features:** 5 (anomalous payment review), as changed by `factory/prds/002-change.md`.

**Exit criteria:** AT-082 to AT-089 enabled and passing, with AT-001 to AT-081 still passing unedited.

**Size:** small (2 tasks: T035 and T036).

## M5 — Install on Proxmox

**Goal:** anyone with a Proxmox VE server installs Spend Tracker by pasting one command into its shell, and updates it safely later; the default port is 7736 everywhere (increment 3, `factory/prds/003-proxmox.md`).

**PRD features:** increment 3's "Changes to Existing Features" (port, private-repository notes) and New Features 1 to 4 (one-command install, installed app, updating, README).

**Exit criteria:** AT-090 to AT-108 enabled and passing, with AT-001 to AT-089 still passing unedited. The Docker and installer container tests run in CI. A real Proxmox install is the maintainer's test, after the increment, and is reported as not yet confirmed.

**Size:** medium (3 tasks: T037 to T039).

## M6 — Hide transactions

**Goal:** the user can hide a transaction instead of deleting it, from the edit drawer or the Review page; it is counted nowhere, and can be seen and unhidden again (increment 4, `factory/prds/004-import-fixes.md`).

**PRD features:** 5 (review cards), 6 (transactions list), 8 (edit drawer), as changed by increment 4, and its New Features 1 to 3.

**Exit criteria:** AT-109 to AT-128 enabled and passing, with AT-001 to AT-108 still passing unedited.

**Size:** medium (3 tasks: T040 to T042).

## M7 — Faster reviewing and bulk changes

**Goal:** tidying transactions is quicker: Review is one continuous list with Delete on its cards, the Transactions page shows a week, month, year, all time or a custom range, and rows can be deleted directly or changed and deleted in bulk; the dashboard's stray caption is gone and the app has a favicon (increment 5, `factory/prds/005-change.md`).

**PRD features:** 5 (Review page), 6 (transactions list and dashboard), 8 (row actions), as changed by increment 5, and its New Features 1 to 5.

**Exit criteria:** AT-129 to AT-157 enabled and passing, with AT-001 to AT-128 still passing unedited.

**Size:** large (6 tasks: T043 to T048).

## M8 — Reporting

**Goal:** the user can see their spending for any timeframe, compared with the one before, narrowed to one category and broken down by category and merchant, on a new Reporting page that takes over the "Spend over time" chart; Insights shows the merchants behind a category increase (increment 6, `factory/prds/006-change.md`).

**PRD features:** increment 6's New Features 1 to 5, and its changes to Feature 6 (dashboard), Feature 7 (insights) and the navigation.

**Exit criteria:** AT-158 to AT-186 enabled and passing, with AT-001 to AT-156 still passing unedited. AT-157 is superseded by AT-173.

**Size:** large (6 tasks: T049 to T054).

## M9 — Reporting fixes

**Goal:** an upgrade never leaves the browser using the previous version's scripts and styles, and Reporting shows where the user's regular spending changed, without one-off purchases (increment 7, `factory/prds/007-spend-tracker-reporting-fixes.md`).

**PRD features:** increment 7's changes to existing features 1 (versioned static files) and 2 (changes in regular spending). No new features.

**Exit criteria:** AT-187 to AT-198 enabled and passing, with AT-001 to AT-186 still passing unedited. AT-177 is superseded by AT-192 and AT-178 by AT-193.

**Size:** small (2 tasks: T055 and T056).
