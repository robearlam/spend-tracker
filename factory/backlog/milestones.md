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

**Size:** medium (about 6 tasks). Planned when M1 finishes.

## M3 — Release it

**Goal:** the maintainer can cut a semantic-version release from GitHub Actions that publishes the Docker image to GHCR and creates a GitHub Release. The running version is visible in the app.

**PRD features:** 10 (versioning and GitHub releases).

**Exit criteria:** AT-073 to AT-081 enabled and passing. The workflow is checked structurally; the factory never runs a release.

**Size:** small (about 3 tasks). Planned when M2 finishes.
