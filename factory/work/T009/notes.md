# T009 orchestrator notes

- Plan, Build advanced. Build commit 3976662; validate all passed (945 passed, 45 skipped).
- Starter rules ship real well-known brands: PRD line 173 requires it (global and national brands, no local or personal ones). Not a hygiene violation.
- Correctness pass (code-review medium, src only): 6 findings, all passed to QA to confirm or reject:
  1. repositories/transactions.py:221 recategorise ignores longest-keyword precedence (important)
  2. repositories/transactions.py:231 SQL ILIKE differs from domain matching (important)
  3. services/rules.py learn_rule empty/truncated value creates dead rule (nit)
  4. routes/transactions.py:1942 error re-render resets selected category (nit)
  5. routes/transactions.py:1846 _safe_next prefix check too loose (nit)
  6. services/rules.py:1273 rename makes starter rules inactive (pre-existing; deferred to T011 per plan)
- QA outcome: Pass With Minor Issues. Findings 1, 4 and 5 confirmed non-blocking; 2 and 3 rejected (Low nits); 6 deferred to T011.
- Unverified: whether the Playwright browser tests actually ran (QA could not confirm per-test). factory/work/T009/review.md duplicates qa.md; harmless.

## Follow-ups
- Align re-categorisation with the categoriser: run candidates through Categoriser.assign and move only rows where the new rule wins; add maxlength=255 to the keyword input; tighten `_safe_next`; keep the rejected category selected on error. T011 or T012 (both reuse `recategorise_matching`).
