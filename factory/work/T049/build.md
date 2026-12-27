# Build Record — T049: Share the timeframe resolver and picker

Task: T049
Run: RUN-2026-12-28-T049-BUILD
Date: 2026-12-28

## Summary

Moved the Transactions page's timeframe resolver and picker to places another page (Reporting, T050) can use, as the plan describes. No visible change is intended.

- `TimeframeView`, `_choices` and `resolve_timeframe` (formerly `_resolve_timeframe`) now live in `services/timeframes.py`, with their bodies unchanged. `services/transactions.py` imports them; `TimeframeView` is an explicit re-export.
- The picker, arrows, custom range form and range error now live in the macro `timeframe_picker(timeframe, date_format, href, action, hidden=())`. The Transactions page calls it with `/transactions` and its `q`, `category` and `type` pairs.
- Added one unit test for the resolver and one rendering test for the macro with another action.

Assumptions and follow-ups:

- The Transactions mockups predate the timeframe picker, "Show hidden", row selection and delete, so the screenshots differ from them in those elements and in seeded data. This task adds none of those differences; the picker markup is the same as before the move.

Standards Additions:

- `services/timeframes.py` (shared timeframe resolver) and `templates/macros/timeframe_picker.html` (shared picker).

## Files Changed

- `src/spend_tracker/services/timeframes.py` (new)
- `src/spend_tracker/services/transactions.py`
- `src/spend_tracker/web/templates/macros/timeframe_picker.html` (new)
- `src/spend_tracker/web/templates/transactions/index.html`
- `tests/unit/test_timeframes_service.py` (new)
- `tests/integration/test_timeframe_picker.py` (new)

No existing test file was edited. No CI, dependency or schema change.

## Validation Evidence

Final run, `factory/validate all`: PASS (5/5).

| Check | Result |
|---|---|
| lint | PASS (4 import contracts kept, hygiene clean) |
| typecheck | PASS (no issues in 284 source files) |
| build | PASS |
| test | PASS (2865 passed, 45 skipped) |
| screens | PASS (19 passed) |

Earlier in this pass, before the rendering test and the macro were added: `factory/validate lint` PASS, `factory/validate typecheck` PASS (283 source files), `factory/validate test` PASS (2864 passed, 45 skipped). No validate-fix round was needed.

`factory/screens/transactions.png` and `transactions-phone.png` were reviewed beside the mockups at desktop and phone width.

## Acceptance Tests Enabled

None. The plan turns on no acceptance tests for this task.
