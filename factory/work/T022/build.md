# Build Record — T022: Subscriptions audit, price rises and the ranked page

Task: T022
Run: RUN-2026-12-21-T022-BUILD
Commit: d4fca46

## Summary

Implemented the plan's seven slices in order.

- Domain (`domain/recurring.py`): `Charge`, `Subscription`, `PriceRise`, `monthly_charges`, `within_band` (integer, cent-rounded 10% band), `recurring_run` (3 of the 4 months ending at the selected one, largest cluster wins), `find_subscription`, `find_price_rise`. `PRICE_RISE_WINDOW_MONTHS = 12` added to `thresholds.py`.
- Recommendations (`domain/insights.py`): `subscriptions_recommendations` (audit with no saving, category call-outs, "new this quarter" entries, never "Other", no double counting) and `price_rise_recommendation`.
- Queries (`db/repositories/insights.py`): `recurring_candidate_charges` (19-month lookback, only merchants billed in the selected month) and `first_purchase_dates`.
- Service (`services/insights.py`): `SubscriptionLine`, `PriceRiseLine`, new `InsightsReport` fields, `_subscription_items`, called outside the `ready` gate so the rules run for any month.
- Templates: `_recurring.html` and `_price_rises.html`, included from `index.html` after the above-usual grid. Recurring rows carry `data-testid="subscription-row"`. One markup for both widths; totals sit under the list on desktop and above it on a phone.
- Four acceptance tests enabled (below). Screens compared with `insights.png` and `insights-phone.png`.

Deviations and notes:

- Existing history-rule tests (`test_insights_service.py`, `test_insights_routes.py`) used a monthly merchant that jumps in November, which is now rightly a recurring payment with a price rise. I made those tests ignore `subscriptions` and `price_rise` entries (a `_history` / `_kinds` filter, and a total that sums the listed savings). No acceptance assertion was touched.
- `tests/screens/test_screens.py`: the insights screens now also seed six monthly payments (fictional merchants), so the new cards render populated and can be compared with the mockups. The mockup's STREAMBOX merchant is replaced by BRIGHTBOOKS ONLINE because the design dataset already uses STREAMBOX with other dates.
- Screen compare: layout, columns, chips, totals and phone stacking match the mockups. The mockup's Budgets card is absent (T023). On a phone the totals are one tinted block rather than two tiles, because the plan asks for one element with no duplicate testids.
- `PENDING_RULES` in the acceptance module is now unused and left in place, as the plan says.

## Files Changed

- `src/spend_tracker/domain/thresholds.py` (PRICE_RISE_WINDOW_MONTHS)
- `src/spend_tracker/domain/recurring.py`
- `src/spend_tracker/domain/insights.py`
- `src/spend_tracker/db/repositories/insights.py`
- `src/spend_tracker/services/insights.py`
- `src/spend_tracker/web/templates/insights/index.html`
- `src/spend_tracker/web/templates/insights/_recurring.html` (new)
- `src/spend_tracker/web/templates/insights/_price_rises.html` (new)
- `tests/unit/test_recurring.py`, `tests/unit/test_insights_domain.py`, `tests/unit/test_insights_service.py`
- `tests/integration/test_insights_routes.py`
- `tests/integration/test_insights_performance.py` (new)
- `tests/screens/test_screens.py`
- `tests/acceptance/test_f07_insights.py` (four skip decorators removed, nothing else)
- `factory/backlog/acceptance.toml` (AT-062, AT-063, AT-064, AT-070 set to enabled)
- `factory/decisions.md` (one decision added through `factory-state`)

No migration, no dependency, no CI change.

## Validation Evidence

Run from the project root after the final edit:

- `factory/validate all`: PASS (5/5)
  - lint: PASS (ruff check, ruff format check, lint-imports 4 kept 0 broken, bandit, repo hygiene)
  - typecheck: PASS (mypy strict, 209 source files)
  - build: PASS
  - test: PASS, 1822 passed, 15 skipped (pending ones: budgets, dismiss, F10 releases and similar)
  - screens: PASS, 19 passed (`factory/screens/insights.png` and `insights-phone.png` read beside the mockups)
- Earlier targeted runs while building: `uv run pytest tests/acceptance/test_f07_insights.py` (9 passed, 3 skipped), `tests/unit/test_recurring.py` (55 passed), `tests/unit/test_insights_domain.py` (55 passed), `tests/unit/test_insights_service.py` (36 passed), `tests/integration/test_insights_routes.py` (29 passed), `tests/integration/test_insights_performance.py` (1 passed, the 5,000-row page answers well under 1 s).

## Acceptance Tests Enabled

- AT-062 `test_f07_subscriptions_audit_lists_recurring_payments_with_totals`
- AT-063 `test_f07_several_recurring_payments_in_one_category_are_called_out`
- AT-064 `test_f07_price_rise_on_a_recurring_payment`
- AT-070 `test_f07_recommendations_are_ranked_by_annual_saving_with_a_total`

Skip decorators deleted, `enabled = true` set in `factory/backlog/acceptance.toml`. All four pass. The dismiss and budget tests stay pending (T024, T023).

## Assumptions and Follow-ups

- A recurring payment's category, last-charged date and linked transaction are those of its selected-month charge (the largest purchase of the month).
- Any positive rise counts as a price rise (PRD "went up"); a threshold could come later, as the plan's risks note.
- The audit, call-out and new entries link only the selected-month charge of each subscription, not the earlier ones.
- T024 can add the dismiss button inside the existing `subscription-row`; T023 adds the Budgets card beside "Above your usual".

## Standards Additions

- Test ids: `subscription-row`, `subscription-merchant`, `subscription-category`, `subscription-monthly`, `subscription-annual`, `subscription-new`, `subscription-rise`, `subscriptions-total`, `recurring-empty`, `price-rise-row`, `price-rises-empty`.
- Recommendation `data-kind` values `subscriptions` and `price_rise`; keys `audit`, `category:<id>`, `new:<merchant>` and the merchant name.
