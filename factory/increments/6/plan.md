# Increment Plan — Increment 6

Date: 2026-12-28

## Overview <!-- required -->

One new milestone, M8 "Reporting", in two epics (E18, E19) and six tasks. The shared timeframe code moves first, on its own with no change in behaviour (T049). Then the Reporting page with its timeframe, comparison, category and menu item (T050), the chart that moves to it from the Dashboard (T051), the breakdown (T052) and the merchant reports with the performance check (T053). The category increase on Insights (T054) only needs the page it links to. The design is ADR-014, the amended ADR-011 and ADR-013, and design standard section 8.

`factory/design/` has no mockup for Reporting or the richer recommendation. Its Dashboard mockup still shows the chart; the PRD governs.

## Acceptance Test Changes <!-- required -->

- **New:** (all M8)
  - AT-158 to AT-165, T050, `tests/acceptance/test_f12_reporting.py`
  - AT-166 to AT-171, T051, `test_f12_reporting_chart.py`
  - AT-172 and AT-173, T051, `test_f06_dashboard_reporting.py`
  - AT-174 to AT-176 (T052) and AT-177 to AT-182 (T053), `test_f12_reporting_reports.py`
  - AT-183 to AT-186, T054, `test_f07_insights_increase.py`
- **Superseded:** AT-157 (`test_f06_dashboard_caption.py`), replaced by AT-173. Allowed by the change intake's Behaviour Changes row for Feature 6, "the panel is no longer on the Dashboard. The chart is on the Reporting page". It is the only test in its file, so T051 deletes the file.

Test support: `tests/support/site.py` gains `ReportView` and its parts, the `report*` driver methods and the category increase fields of `Recommendation`; `html.py` gains `links` and `table_rows`; `builders.py` gains the PRD's example data. The page contract the driver reads is in each task. No new fake is needed.

## Tasks <!-- required -->

- T049: share the timeframe code (S).
- T050: Reporting page with timeframe, comparison and category (L), after T049.
- T051: Spend over time on Reporting, off the Dashboard (L), after T050.
- T052: the breakdown (M), after T051.
- T053: top merchants, what changed, biggest purchases (L), after T052.
- T054: merchants behind a category increase (M), after T050.

Nothing is carried over.
