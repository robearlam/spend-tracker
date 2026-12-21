# QA Review — T021: Category creep, frequent small purchases and biggest risers

Task: T021
Run: RUN-2026-12-21-T021-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: RESULT PASS (5/5). lint, typecheck, build and screens pass, and test shows 1763 passed, 19 skipped (all other tasks' pending tests). There are no blocking issues. The non-blocking items are listed below.

## Acceptance Criteria Review

1. Category creep: met. `category_creep` requires month > 0, average > 0, `excess*100 > average*CREEP_PERCENT` and excess >= `CREEP_MIN_MINOR`. The window comes from `average_window`, and negative months count as 0 in `monthly_average`. The title, detail and saving (excess x 12) match the plan. Linked transactions are the month's rows in the category. Boundaries are unit tested (exactly 20%, $19.99, $20.00). AT-061 passes.
2. Frequent small purchases: met. The rule is strict `< SMALL_PURCHASE_MAX_MINOR`, at least 8 purchases, purchases only, and saving = total x 6. The 7/8/9 and $25.00 cases are unit tested. AT-065 passes.
3. Biggest risers: met. The rule uses the same window, a $30.00 minimum, a requirement of earlier positive spend, and a skip set built from creep categories and small-purchase merchants. It keeps the top 3 by increase and then by name. Saving is increase x 12.
4. Ranking and total: met. The new items join `rank` and `total_saving` through `InsightItem`, and each keeps `data-testid="recommendation"`.
5. "Above your usual" card: met. `_above_usual.html` shows the heading, the context text, the colour dot and the muted empty line. It is rendered only when `enough_history` is true, and rows use `data-testid="above-usual"`. The template has no inline styles or scripts, and its colours are token classes.
6. Under 3 months: met. `_history_items` runs only inside `if ready`, and `above_usual` is `[]` otherwise. The existing less-than-three-months test passes, and an integration test covers the card's absence.
7. SQL aggregates: met. Category and merchant monthly totals are grouped in SQL over the window, and only the selected month's rows are loaded.
8. Unit and integration tests pass, and `factory/validate all` passes.

The diff of `tests/acceptance/test_f07_insights.py` removes only the two `skip` decorators, so assertions are unchanged. `factory/backlog/acceptance.toml` enables AT-061 and AT-065 only. No workflow files changed. The screens test passes. The mockup has no distinct rows for this card's data, and the Build record says the empty-state card renders in the left grid cell.

## Correctness Pass Findings

1. `services/insights.py:487` (double-counting in total saving): confirmed as behaviour, but it is a spec question, not a defect. A small-purchases item inside a creeping category is not skipped, because the task and plan decision 7 scope the skip to risers. The plan's Risks section records it, and AT-070 checks only order and sum consistency. It is non-blocking, and I logged my resolution in the decision log. T022 should revisit it.
2. `services/insights.py:427` (risers do not skip `Other`): rejected. `Other` never creeps, so no creep item exists for its merchants and there is no double count. Risers from `Other` are valid.
3. `domain/insights.py:208` (the "12-month average" wording): confirmed as a cosmetic point. The wording is the PRD's, and the plan fixes it. With a window of 3 to 11 months, the label is slightly loose. It is non-blocking and low severity.
4. `domain/thresholds.py:117` (the "at most" comment against strict `<`): confirmed as a comment nit. The code matches the PRD ("under $25") and the plan. It is non-blocking and low severity.

## Issues

1. Low, non-blocking: the total saving can double-count a small-purchases item that sits inside a creeping category (finding 1). It is an accepted, documented trade-off, so it does not block.
2. Low, non-blocking: the `SMALL_PURCHASE_MAX_MINOR` comment says "at most", but the code is strict `<` (finding 4). It is a comment fix only.
3. Low, non-blocking: the title says "12-month average" even when the window has fewer months (finding 3). It is the PRD wording.
4. Low, non-blocking: the build deviated from the plan by excluding `Other` from creep, with a decision recorded. It is reasonable, and the frozen acceptance tests are unchanged. It is recorded as a spec note, not a defect.

## Test Coverage Review

- Every criterion has a test that would fail without the change:
  - `tests/unit/test_insights_history_rules.py` covers the creep, small-purchase and riser boundaries, the PRD example, short and negative histories, and brace-safe names.
  - `tests/unit/test_insights_service.py` covers the history gate, skips, linking, refunds as negative amounts, `Other`, and the ranking and total.
  - `tests/integration/test_insights_routes.py` covers the PRD figures through the page, the card, the empty line, links and the under-3-months case.
- The acceptance tests use the shared `site` and `builders` fixtures. No new test defines its own stand-in for an internal interface.
- No earlier active test had its assertions weakened.

## Follow-ups

Candidate follow-up task: tidy the T021 non-blocking items together with T022's ranking work.
- De-duplicate a small-purchases item that sits inside a creeping category, or document the overlap in the total.
- Change the `SMALL_PURCHASE_MAX_MINOR` comment to "under".
- Make the title show the real window length when it is under 12 months.
