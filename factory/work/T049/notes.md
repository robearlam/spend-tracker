# T049 notes

- Correctness pass (medium): 0 findings; nothing for QA to resolve.
- QA (RUN-2026-12-28-T049-QA): Pass With Minor Issues, no blocking issues.
- Not verified: no before-change screenshot; "no visible change" rests on the markup comparison.
- Carry-forward (T050): use `services/timeframes.resolve_timeframe` and the
  `macros/timeframe_picker.html` macro.

## Follow-ups

- Add a test that the Transactions custom range form keeps the `category` filter
  (`templates/transactions/index.html:34`); Reporting's range form needs the same in T050.
