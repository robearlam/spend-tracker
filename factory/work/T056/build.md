# Build Record — T056: Changes in regular spending

Task: T056
Run: RUN-2026-12-28-T056-BUILD
Date: 2026-12-28
Commit: 9dbe86b

## Summary

Reporting's "What changed" panel is now "Changes in regular spending" and lists only regular
merchants: a visible purchase in at least 3 calendar months of the 12 ending with the timeframe's
last month (ADR-016). Implemented as planned, in all five slices:

- Constants `REGULAR_MERCHANT_MONTHS` and `REGULAR_MERCHANT_WINDOW_MONTHS`, and
  `regular_merchant_window` in `domain/periods.py`.
- One grouped query, `regular_merchants`; `_movers` filters both periods by it before ranking.
- "Nothing to compare" is judged on all merchants, before the filter. With no regular change the
  panel shows `No changes in your regular spending` (`data-testid="mover-none"`).
- The `New` marker and `Mover.is_new` are gone (Insights' marker is untouched).
- AT-177 and AT-178 removed; README and CHANGELOG reworded.

## Files Changed

- `src/spend_tracker/domain/thresholds.py`, `periods.py`, `reports.py`
- `src/spend_tracker/db/repositories/reports.py`
- `src/spend_tracker/services/reporting.py`
- `src/spend_tracker/web/templates/reporting/_what_changed.html`, `index.html` (comment only)
- `tests/unit/test_periods.py`, `test_reporting_service.py`, `test_reports_domain.py`
- `tests/integration/test_hidden_equivalence.py`
- `tests/acceptance/test_f12_reporting_regular.py`, `test_f12_reporting_reports.py`
- `tests/support/site.py`, `tests/screens/test_screens.py`
- `factory/backlog/acceptance.toml`, `README.md`, `CHANGELOG.md`

## Validation Evidence

Final run of `factory/validate all`: PASS (5/5).

| Command | Result |
|---|---|
| lint | PASS (ruff, format check, lint-imports 4 kept 0 broken, bandit, repo hygiene, shellcheck) |
| typecheck | PASS (mypy, no issues in 296 source files) |
| build | PASS |
| test | PASS: 3085 passed, 21 skipped, 1 warning |
| screens | PASS: 21 passed, 1 warning |

Earlier rounds: the first `factory/validate all` failed on lint (one line too long in a new unit
test), the second on lint (format check of two test files). Both were fixed; typecheck, build,
test and screens passed in all three runs. The skips shown in the output include the pending T055
tests in `test_f13_static_versions.py`, which belong to another task.

Screenshots `factory/screens/reporting.png` and `reporting-phone.png` were read: the panel has the
new heading, one risen row (METRO FUEL) and one fallen row (FRESHWAY SUPERMARKET), in two columns
on desktop and one on a phone. There is no mockup for this page. Dark mode was not rendered; the
panel uses the existing token classes only.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f12_reporting_regular.py`, skip decorators removed (and the then
unused `import pytest`), `enabled = true` in `factory/backlog/acceptance.toml`:

- AT-192 `test_f12_only_regular_merchants_that_rose_are_listed`
- AT-193 `test_f12_regular_changes_are_hidden_with_nothing_to_compare`
- AT-194 `test_f12_a_one_off_in_the_previous_month_has_not_fallen`
- AT-195 `test_f12_a_regular_merchant_with_less_or_no_spend_has_fallen`
- AT-196 `test_f12_two_months_of_purchases_is_not_yet_regular`
- AT-197 `test_f12_regular_merchants_that_did_not_change_say_so`
- AT-198 `test_f12_a_week_compares_regular_spending_with_the_week_before`

## Standards Additions

- Test id `mover-none` (the panel's empty message).
- Thresholds `REGULAR_MERCHANT_MONTHS`, `REGULAR_MERCHANT_WINDOW_MONTHS`.

## Assumptions and Follow-ups

- No new assumptions beyond the plan's, and no new decisions were logged by this pass.
- A merchant stored under two names is judged separately (accepted in ADR-016).
