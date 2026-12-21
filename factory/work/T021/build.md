# Build Record — T021: Category creep, frequent small purchases and biggest risers

Task: T021
Run: RUN-2026-12-21-T021-BUILD
Date: 2026-12-21

## Summary

Implemented the three history rules from the plan in the slot T020 left in the Insights service.

- Domain (`domain/insights.py`): `monthly_average`, `MonthSeries`, `AboveAverage`, `MonthPurchase`, `SmallPurchases`, `category_creep`, `creep_recommendation`, `frequent_small_purchases`, `small_purchases_recommendation`, `biggest_risers`, `riser_recommendation`, and `_literal` for brace-safe names.
- Repository (`db/repositories/insights.py`): `merchant_spend_by_month` (grouped in SQL) and `month_spending` with `SpendRow`. Category monthly totals reuse `reports.spend_by_month_and_category`.
- Service (`services/insights.py`): `_history_items`, `AboveUsual`, and `InsightsReport.above_usual`. All three rules run only when `enough_history` is true, and their items join the ranked list and the total.
- Templates: new `insights/_above_usual.html`, included from `insights/index.html` in a `lg:grid-cols-2` grid. The second cell is left empty for T023. Rows use `data-testid="above-usual"`, not `recommendation`.
- `thresholds.py`: comments corrected (merchants, 12-month monthly average, "not wired yet" dropped). Values unchanged.
- No routes, schema, Alembic revision or dependencies changed.

One deviation from the plan (recorded as a decision): creep skips the `Other` category (`is_other`). The plan assumed `Other` has no history in AT-065. In that test the bookshop history is also uncategorised and lands in `Other`, so `Other` would creep and its card (which links the cafe purchases) would rank first and shadow the small-purchases card. `Other` is the catch-all for unmatched payments, so excluding it is reasonable, and the frozen acceptance tests are unchanged.

## Files Changed

- `src/spend_tracker/domain/insights.py`
- `src/spend_tracker/domain/thresholds.py` (comments only)
- `src/spend_tracker/db/repositories/insights.py`
- `src/spend_tracker/services/insights.py`
- `src/spend_tracker/web/templates/insights/_above_usual.html` (new)
- `src/spend_tracker/web/templates/insights/index.html`
- `tests/acceptance/test_f07_insights.py` (two skip decorators deleted, nothing else)
- `factory/backlog/acceptance.toml` (AT-061, AT-065 `enabled = true`)
- `tests/unit/test_insights_history_rules.py` (new: creep boundaries, PRD example, short and negative history, small-purchase 7/8/9 and $25.00, halving arithmetic, risers top 3, $29.99/$30.00, skips, brace names)
- `tests/unit/test_insights_service.py` (history gate, linking, refunds as negative amounts, merchant totals net refunds and ignore repayments, Other never creeps, ranking and total)
- `tests/integration/test_insights_routes.py` (PRD figures through the page, Above your usual card, empty line, links, under 3 months)
- `factory/decisions.md` (via `factory-state decision add`)

## Validation Evidence

- `factory/validate all`: RESULT PASS (5/5). The first run failed lint on import order in `services/insights.py`. I fixed it with `uv run ruff check --fix` and ran `factory/validate all` again.
  - lint: PASS (ruff, format, lint-imports 4 kept 0 broken, bandit, hygiene clean)
  - typecheck: PASS (mypy strict, 208 source files)
  - build: PASS
  - test: PASS, 1763 passed, 19 skipped (all remaining skips are other tasks' pending tests)
  - screens: PASS, 19 passed. `factory/screens/insights.png` was read: the "Above your usual" card renders below Recommendations with the muted empty line, in the left grid cell.
- Validate-fix rounds used: 1 of 3.

## Acceptance Tests Enabled

- AT-061 `tests/acceptance/test_f07_insights.py::test_f07_category_creep`: passes.
- AT-065 `tests/acceptance/test_f07_insights.py::test_f07_frequent_small_purchases`: passes.
- Both are set to `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- `Other` is excluded from creep (see Summary). T022/T023 should not rely on `Other` creeping.
- A purchase inside a creep category can still produce a small-purchases item, as the plan's Risks section notes. T022 (AT-070) checks only order and sum consistency.
- A riser needs positive spend in at least one window month, as the plan says.

### Standards Additions

- `data-testid="above-usual"`: one row of the "Above your usual" card on the Insights page.
