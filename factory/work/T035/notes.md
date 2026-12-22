# T035 notes

## Build
- Commit cc10010; `factory/validate all` passed (2330 passed, 4 skipped: group Undo for T036, three Docker).
- Build's stated limits: criterion 13's statement-count test covers identical members only; a refused save on a single card shows no message with JavaScript (pre-existing, left as planned).

## Correctness pass
- `/code-review medium`: 6 findings (1 important, 4 pre-existing, 1 nit), none reproduced. All passed to QA.

## QA
- Pass With Minor Issues, no blocking; QA re-ran `factory/validate all` (passed).
- All 6 findings confirmed by reading the code, none reproduced. 1 (stale group card overwrites a category set elsewhere) is accepted by the plan and recorded in the decision log; 2-5 predate the task; 6 is new, low, fixed by a reload.

## Carry-forward to T036
- Group Undo is not built yet (its test stays skipped).

## Follow-ups
- "Review card save edge cases": stale group card overwriting a category set elsewhere; refused single-card save showing nothing with JavaScript; no reload note after clearing all 50 cards on a page; 500 on an oversized `category_id`.
