# Increment Plan — Increment 7

Date: 2026-12-28

## Overview <!-- required -->

One new milestone, M9 "Reporting fixes", in two epics and two independent tasks. Versioned static addresses go first (T055, E20), because it fixes the fault seen after the last upgrade. Regular spending follows (T056, E21). The design is ADR-015, ADR-016 and design standard section 8. There is no migration, new dependency or new route.

## Acceptance Test Changes <!-- required -->

- **New:** (all M9)
  - AT-187 to AT-191, T055, `tests/acceptance/test_f13_static_versions.py`
  - AT-192 to AT-198, T056, `tests/acceptance/test_f12_reporting_regular.py`
- **Superseded:**
  - AT-177, replaced by AT-192. Allowed by the change intake's Behaviour Changes rows "only **regular merchants** are listed" and "The `New` marker is removed".
  - AT-178, replaced by AT-193. Allowed by the row "The heading becomes `Changes in regular spending`".

Both superseded tests share `test_f12_reporting_reports.py` with active tests, so T056 removes only their two functions.

Test support: `tests/support/site.py` gains `Site.run_as(version)`, `Mover.text` and `ReportView.no_regular_changes`; `html.py` gains `static_addresses`. T055 adds `version=` to the `app_factory` fixture (ADR-015), which `run_as` needs. No new fake is needed.

AT-191 already passes against the current code: it guards against a chart that draws no bars.

## Tasks <!-- required -->

- T055: static file addresses carry the running version (M).
- T056: changes in regular spending (M).

Nothing is carried over.
