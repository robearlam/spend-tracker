# Changelog

All notable changes to Spend Tracker are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed

- After an upgrade, the browser now loads the new version's styles, scripts and icons rather than
  saved copies of the old ones.

### Changed

- Spend over time is now on Reporting, follows its timeframe and category, and the Dashboard links
  there.
- Review is one list that loads 50 more cards as you near the end, in place of numbered pages.
  Reviewing or hiding cards first never skips or repeats one.

### Added

- A Reporting page: total spend for a week, month, year, all time or a custom range, its change
  from the timeframe before, and a filter for one category.
- A breakdown on Reporting by category, or by merchant for one category, with each one's share and
  change. Press a category to see only that category.
- Top merchants, changes in regular spending (merchants bought from in at least three months of the
  last twelve) and biggest purchases on Reporting. Open a merchant to see its transactions, or go on
  to the same selection on the transactions list.
- Delete a transaction from its row on the transactions list, or delete ticked or matching
  transactions all at once, after a confirmation.
- Delete a transaction, or a merchant's whole group, from Review after a confirmation.
- A favicon on every page, and a home-screen icon for phones.
- A category that is well above its usual level on Insights now shows the previous months, the
  merchants behind the increase and a link to Reporting.
- Tick transactions on the list, or every one matching the timeframe and filters, and give them
  all a category at once. No rule is learned and repayments are skipped.
- Choose a week, month, year, all time or a custom range on the transactions list.
- Milestone 1: create your account and sign in.
- Import statement PDFs, with a preview and handling of duplicate transactions.
- Categories and rules that sort transactions and learn from your corrections.
- A dashboard with monthly spending by category.
- Edit transactions, and export your data.
- A Docker image and Compose file for self-hosting.
- Upgrade, version pinning and backup instructions for the published Docker image.
- Milestone 2: a review page for payments that need a look.
- Checks that flag unusual payments.
- Rule-based saving insights.
- Monthly budgets for categories.
- Hide a transaction from the edit drawer, or from Review with Undo: it is left out of lists,
  totals, checks and exports, and importing its statement again does not bring it back. Show hidden
  on the transactions list shows every hidden transaction, each with Unhide.
- Request hardening: size limits, safer account set-up and caching rules.
- A version bump script and a manual release workflow.
- A one-command Proxmox installer (LXC container) with `update` and automatic fallback to the
  previous version.

### Changed

- The version now comes from the release tags instead of a line in `pyproject.toml`, and a
  release pushes only its tag, so it works with a protected `main`.
- The default port is now 7736 instead of 8000, for `spend-tracker serve` and Docker. Docker
  installs need the new `docker-compose.yml`.

### Fixed

- The stray text over the dashboard's Spend over time chart is gone.
