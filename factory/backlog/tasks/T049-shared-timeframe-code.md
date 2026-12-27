# T049 — Share the timeframe resolver and picker
Epic: E18
Milestone: M8
Depends on: None
Size: S
Priority: 100
Acceptance tests: None

## Summary

The Transactions page's timeframe code can be used by another page, with no change in behaviour (ADR-014, ADR-013 amendment).

## Scope

In scope: `TimeframeView` and `resolve_timeframe` in a new `services/timeframes.py`, imported by `services/transactions.py`; the picker, arrows and custom range form in `templates/macros/timeframe_picker.html`, which takes the form's action and extra hidden fields.

Out of scope: any visible change; the Reporting page.

Design: factory/design/screens/transactions.png (the screen is unchanged).

## Acceptance Criteria

- `transactions.TimeframeView` still resolves and `list_transactions` behaves as before.
- The Transactions page uses the macro with action `/transactions`; test ids, link texts and hidden fields are unchanged.
- Existing tests pass unedited, including AT-140 to AT-148.
- The screen matches its mockup's layout, components and states at desktop and phone width.
