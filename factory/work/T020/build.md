# Build Record — T020: Insights page, ranking, and the fees and interest rule

Task: T020
Run: RUN-2026-12-21-T020-BUILD
Commit: "T020: Insights page, ranking framework and the fees and interest rule" on `task/T020-insights-page-and-fees`

## Summary

Added the Insights page at `GET /insights?month=YYYY-MM`, built on a pure rule framework in `domain/insights.py` (`Recommendation`, `rank`, `total_saving`, `enough_history`, fee keyword detection, `fees_recommendation`). The first rule is fees and interest, with a tip tied to what was found (interest gives the pay-in-full tip, foreign or international fees give the no-foreign-fee-card tip, anything else gives a pay-on-time tip). The saving is the 12-month net total (purchases minus refunds, repayments ignored) of the matching charges.

- A repository (`db/repositories/insights.py`) and a service (`services/insights.py`) assemble the report: month clamping and picker as on the dashboard, a count of calendar months with data, the fees rule always, and an empty extension point for history rules (T021 to T023).
- Under 3 calendar months of data the page shows `Import at least 3 months of statements for recommendations`.
- Titles and details are placeholder templates plus an `amounts` mapping, filled by the new `insight_text` Jinja filter. `compact_money` shows whole amounts without cents. Services do no money formatting.
- Templates: `insights/index.html` (header, picker, empty state, history note, total card, ranked list card) and `insights/_recommendation.html` (collapsed `<details>` of linked transactions, each linking to `/transactions?month=..&q=..`).
- `Site.insights()` is implemented. The screens `insights` and `insights-phone` are delivered and compared with the mockups for the sections that exist (total card and ranked list card match the mockup's card and amber-soft block styling; the mockup's sections owned by T021 to T023 are intentionally absent).
- All 13 constants for the seven rules are in `domain/thresholds.py`; only `FEE_KEYWORDS`, `FEES_WINDOW_MONTHS` and `INSIGHTS_MIN_MONTHS` are wired.

## Files Changed

Source:
- `src/spend_tracker/domain/thresholds.py`: fee keywords, windows and the unused rule constants.
- `src/spend_tracker/domain/insights.py` (new): the pure framework and the fees rule.
- `src/spend_tracker/db/repositories/insights.py` (new): `months_with_data_until`, `fee_candidates`.
- `src/spend_tracker/services/insights.py` (new): `insights_for_month` and its report dataclasses.
- `src/spend_tracker/web/formatting.py`, `web/templating.py`: `compact_money`, `insight_text`, filter registration.
- `src/spend_tracker/web/routes/insights.py` (new), `app.py`: route and wiring.
- `src/spend_tracker/web/templates/insights/index.html`, `insights/_recommendation.html` (new).

Tests and support:
- `tests/unit/test_insights_domain.py`, `tests/unit/test_insights_service.py`, `tests/integration/test_insights_routes.py` (new).
- `tests/unit/test_web_formatting.py`: `compact_money` and `insight_text`.
- `tests/support/site.py`: `Site.insights()`.
- `tests/acceptance/test_f07_insights.py`: removed the skip decorator from three tests only.
- `tests/screens/test_screens.py`: `insights` and `insights-phone` delivered, with a local seed (design history plus one `INTEREST CHARGED` row).
- `factory/backlog/acceptance.toml`: AT-066, AT-067, AT-072 set `enabled = true`.

## Validation Evidence

Run from the project root, each on its own:
- `factory/validate lint`: PASS (ruff, format, lint-imports 4 kept 0 broken, bandit, hygiene clean).
- `factory/validate typecheck`: PASS (mypy strict, 207 source files).
- `factory/validate all`: PASS (5/5).
  - lint PASS, typecheck PASS, build PASS.
  - test PASS: 1723 passed, 21 skipped (the remaining pending acceptance tests for F7 later tasks and F10), 1 warning.
  - screens PASS: 19 passed, including `insights` and `insights-phone`.
- Validate-fix rounds: 1 (ruff line length and formatting, plus one wrong month in my own window test). No remaining failures.
- Screenshots `factory/screens/insights.png` and `insights-phone.png` read beside `factory/design/screens/insights*.png`: header, subtitle, month picker, card, radius, amber-soft block, icon circle, saving at right and spacing match for the built sections.

## Acceptance Tests Enabled

- AT-066 `test_f07_fees_and_interest_with_the_pay_in_full_tip`: skip decorator deleted, `enabled = true`; passes.
- AT-067 `test_f07_less_than_three_months_of_data_limits_the_recommendations`: skip decorator deleted, `enabled = true`; passes.
- AT-072 `test_f07_insights_show_amounts_in_the_account_currency`: skip decorator deleted, `enabled = true`; passes.

Assertions, inputs and expected text were not changed.

## Assumptions and Follow-ups

- The fees category is found by its default name key (`fees & interest`); once renamed or deleted only the keywords match (tested).
- The fees recommendation lists purchases only; refunds in the year reduce the saving but are not listed.
- A charge in the fees category without a keyword gets the general pay-on-time tip.
- `insight_text` returns the text unchanged if it cannot be filled (unknown name, stray braces), so a bad template never 500s a page. It accepts plain names only (no attribute or index access).
- The mockup's month picker sits slightly lower than mine against the title block; left as the shared header layout used by the dashboard.
- T021 to T023 add their rules inside `services/insights.insights_for_month` under the `if ready:` block (marked with a comment).

## Standards Additions

- `data-testid` values on the Insights page: `recommendation`, `recommendation-title`, `recommendation-saving`, `insights-total`, `insights-section-empty`, `insights-history-note`.
- Jinja filters `compact_money(amount_minor, currency)` and `insight_text(text, amounts, currency)` (placeholder syntax `{name}` and `{name:compact}`).
- Module locations: `domain/insights.py`, `services/insights.py`, `db/repositories/insights.py`, `web/routes/insights.py`, `web/templates/insights/`.
