# T022 notes

- Plan, Build (d4fca46) done; `factory/validate all` re-run by orchestrator: 5/5 pass.
- Build edited earlier history-rule tests (not acceptance assertions); logged in decision log.
- Correctness pass (medium): 4 findings passed to QA. QA: #1 (yearly total double counts a price-rise merchant also inside a call-out) confirmed, non-blocking; #2 (one-off charge listed as subscription) confirmed, non-blocking, matches plan; #3 (category filter) rejected as dead code; #4 (one-off spike counted as price rise) confirmed, non-blocking, plan's stated risk.
- QA verdict: Pass With Minor Issues.

## Follow-ups
- Tighten subscription rules: remove headline-total double count between price-rise and call-out/new-subscription entries, handle one-off spikes in find_subscription/find_price_rise, delete dead category filter in services/insights.py.
