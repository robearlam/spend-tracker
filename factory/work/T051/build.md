# Build record: T051, move Spend over time to Reporting

Run: RUN-2026-12-28-T051-BUILD
Date: 2026-12-28

## Summary

All five slices of the plan are done.

- "Spend over time" is a panel on Reporting that follows the timeframe and category, with day,
  month or year bars. Month and year bars with data open that month or year, keeping the category.
- The Dashboard no longer has the panel and links to Reporting with `See more in Reporting`.
- No migration and no new dependency. No CI change.

Notes for QA:

- A category or merchant whose net spend over the timeframe is zero or negative is never named, but
  its positive bars still count in the "All other" series (criteria 5 and 6). So a chart can show
  only "All other categories"; the `reporting` screenshot does, because November there nets to
  a negative total.
- `ruff format --check` also checks Python blocks in Markdown, so `factory/work/T051/plan.md` got
  two blank lines in its code block. Whitespace only.
- The unused `import pytest` in `test_f06_dashboard_reporting.py` was removed with its two skip
  decorators. No assertion or input changed.
- Screens: `dashboard` and `dashboard-phone` were compared with their mockups; apart from data
  differences that predate this task, the changes are the removed panel and the added link.
  `reporting` and `reporting-phone` have no mockup and were checked by eye.

Assumptions and follow-ups:

- A bar's link is decided from the cut bucket overlapping the data, as the plan says. A custom
  range that starts part way through a month, after that month's last transaction, gives that bar
  no link.
- T052 can reuse `rank_keys` in `services/reporting.py` for the breakdown; its reports go in the
  `report.count != 0` block below the chart in `reporting/index.html`.

## Fix pass: CI failure (RUN-2026-12-28-T051-BUILD-2)

The `docker` job's "Proxmox installer tests" had 3 failures and 8 passes. T051 changed nothing under
`ct/`, `install/` or `tests/support/`.

- Two failures: `curl` got a 503 from raw.githubusercontent.com while `Machine.install` fetched
  `install.func`.
- Third (rollback): the update exited 0 with `description` and `msg_ok` not found. Both come from
  `build.func`, which line 4 of `ct/spend-tracker.sh` fetches with one plain `curl`; if that fails,
  nothing is loaded and the script runs to its last `echo`. The log's excerpt does not show the
  HTTP error for this fetch, so a 503 there is inferred from the code and the other two failures.
- Fix, in `tests/support/installer.py` only: the `curl` shim adds bounded retries to `https://`
  requests that leave the container (local ones, including health checks, are unchanged), and the
  `install.func` fetch uses the same options. New
  `tests/integration/test_installer_curl.py` (5 tests) checks which requests get retries and that
  real `curl` recovers from a 503.
- Not verified locally: the installer tests need Docker and the network, so they were not run.
  CI has to confirm them. A longer outage than the retries cover would still fail them.
- Follow-up, not changed here: on a real system too, `ct/spend-tracker.sh` exits 0 having done
  nothing if that first fetch fails. The line follows the community template (ADR-010).

## Files Changed

This fix pass: `tests/support/installer.py`, `tests/integration/test_installer_curl.py` (new),
`factory/decisions.md`.

The first pass:

- `src/spend_tracker/domain/report_buckets.py` (new): bar unit, buckets and labels.
- `src/spend_tracker/domain/thresholds.py`, `domain/reports.py`: the two bar limits,
  `SPEND_OVER_TIME_MONTHS` removed, `top_series` generic over the key.
- `src/spend_tracker/db/repositories/reports.py`: `spend_by_bucket_and_key`.
- `src/spend_tracker/services/reporting.py`: `OverTime`, `ReportBar`, `ReportSeries`, ranking.
- `src/spend_tracker/services/reports.py`: the Dashboard's over-time series removed.
- `src/spend_tracker/web/charts.py`, `web/routes/reporting.py`, `web/routes/dashboard.py`.
- `src/spend_tracker/web/templates/reporting/index.html`, `templates/dashboard/index.html`.
- `src/spend_tracker/web/static/js/charts.js`: column presses, short labels, empty axis; the
  selected-bar outline removed.
- `CHANGELOG.md`, `factory/backlog/acceptance.toml`, `factory/decisions.md`.
- Tests, new: `tests/unit/test_report_buckets.py`, `tests/integration/test_reporting_browser.py`.
- Tests, updated: `test_reporting_service.py`, `test_reports_domain.py`,
  `test_reports_service.py`, `test_charts_data.py`, `test_reporting_routes.py`,
  `test_dashboard_routes.py`, `test_dashboard_browser.py`, `test_hidden_equivalence.py`,
  `tests/screens/test_screens.py`.
- Tests, deleted: `tests/acceptance/test_f06_dashboard_caption.py` (AT-157, superseded by AT-173).

## Validation Evidence

Fix pass, `factory/validate all`, run once on the code committed by this pass: RESULT PASS (5/5).
lint pass; typecheck pass (291 source files); build pass; test 2986 passed, 25 skipped (the
installer tests are among the skips); screens 21 passed.

First pass, final run on its committed code, `factory/validate all`: RESULT PASS (5/5).

| Check | Result |
|---|---|
| lint | pass (4 import contracts kept, hygiene clean) |
| typecheck | pass, 290 source files |
| build | pass |
| test | pass, 2981 passed, 25 skipped |
| screens | pass, 21 passed |

The 25 skips are the Docker and installer tests (not run in the sandbox) and the pending T052 and
T053 acceptance tests.

Earlier runs in this pass:

1. `factory/validate all`: lint failed (unused import), typecheck failed (query row type), test
   failed (1 failed, 2980 passed: a wrong expectation in a new route test), build and screens
   passed.
2. `factory/validate all`: lint failed (formatting, including the plan's code block), typecheck
   failed (query row type); test (2981 passed, 25 skipped), build and screens passed.
3. `factory/validate lint` and `factory/validate typecheck`: pass. Then the final run above.

## Acceptance Tests Enabled

Skip decorator removed and `enabled = true` set for each; all pass.

- AT-166 to AT-171: `tests/acceptance/test_f12_reporting_chart.py` (six tests).
- AT-172, AT-173: `tests/acceptance/test_f06_dashboard_reporting.py` (two tests).
