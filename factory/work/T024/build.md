# Build Record: T024 "Not relevant" and the dashboard's top three

Run: RUN-2026-12-21-T024-BUILD

## Summary

- Added the `dismissed_recommendation` table (revision `0010`, unique on `kind` + `key`), its repository, and the service functions `dismiss`, `undismiss` and `top_recommendations` in `services/insights.py`. The report build was split into `_ranked_items` and `_build`, so Insights and the dashboard apply dismissals in one place.
- A dismissed subscription is dropped before recommendations are built, so the audit, call-outs, rows and totals all exclude it. A dismissed price rise is dropped the same way. Other kinds are filtered after ranking by stored amount equal to saving, and `above_usual` follows the surviving creep items. Any change in amount, up or down, reinstates the entry.
- Insights: the body moved to `insights/_content.html` (`#insights-content`). Each recommendation article and each subscription row has a `Not relevant` button (`dismiss-recommendation`). The audit and category call-outs have none, per the Plan carry-forward. `new:` notes dismiss their merchant. New routes `POST /insights/dismiss` and `POST /insights/dismiss/undo` return 303 without HTMX, or the body plus an out-of-band toast with Undo with HTMX. An unknown kind or key is a 404. The fees key stays `fees`.
- Dashboard: Recommendations card (top 3 by saving, `See all recommendations` link, empty line, absent with no transactions) after the Transactions card. `phone_list_shown` is a Jinja global replacing the literal 5.
- Polish: category Share is of positive spend, so positive rows sum to 100%. A change that rounds to 0.0% has no percentage, so no chip.
- Driver `Site.dismiss_subscription` implemented. Test helper `forms_by_action` added to `tests/support/html.py`.

## Files Changed

- Source: `db/models.py`, `db/migrations/versions/0010_create_dismissed_recommendation.py`, `db/repositories/dismissals.py`, `domain/errors.py`, `domain/thresholds.py`, `services/insights.py`, `services/reports.py`, `web/routes/insights.py`, `web/routes/dashboard.py`, `web/templating.py`.
- Templates: `insights/index.html`, `insights/_content.html`, `insights/_recommendation.html`, `insights/_recurring.html`, `insights/_dismissed_toast.html`, `macros/dismiss.html`, `dashboard/index.html`, `dashboard/_recommendations.html`.
- Tests: `tests/acceptance/test_f07_insights.py` (skip decorator removed, unused `pytest` import removed), `tests/support/site.py`, `tests/support/html.py`, `tests/unit/test_dismissals_repository.py`, `tests/unit/test_insights_dismissals_service.py`, `tests/unit/test_reports_service.py` (existing share test updated to the new denominator; two new tests), `tests/integration/test_insights_dismiss_routes.py`, `tests/integration/test_dashboard_recommendations.py`, `tests/integration/test_dashboard_performance.py` (adds a recurring merchant with a price rise and asserts the card renders).
- `factory/backlog/acceptance.toml` (AT-071 enabled).

## Validation Evidence

- `factory/validate all`: PASS (5/5), after one lint-fix round.
  - lint: pass (4 import contracts kept, hygiene clean)
  - typecheck: pass (222 source files)
  - build: pass
  - test: 2001 passed, 12 skipped (the skips are pending F10 tests)
  - screens: 19 passed. The dashboard screenshots (1440 px and 390 px) show the new card styled as the Insights panel, after Transactions.
- The 20,000-row dashboard performance test passes within the 1.0 s budget with the recommendation computation running.

## Acceptance Tests Enabled

- AT-071 `tests/acceptance/test_f07_insights.py::test_f07_dismissed_subscription_returns_only_when_its_price_changes`: skip decorator deleted, `enabled = true` in `factory/backlog/acceptance.toml`, passes.

## Assumptions and Follow-ups

- The dashboard screens test uses the existing busy-month seed, so the card shows two recommendations rather than the three a richer dataset would give. The mockup has no recommendations card.
- The optional browser test was not added.
- `_transactions.html` still uses a literal `> 4` for its phone row limit. It is out of the task's scope (a different constant).
- Standards Additions: `data-testid` values `dismiss-recommendation`, `dashboard-recommendation`, `dashboard-recommendation-saving`, `dashboard-recommendations-empty`. Routes `/insights/dismiss` and `/insights/dismiss/undo`. Constant `DASHBOARD_RECOMMENDATIONS_SHOWN`.
