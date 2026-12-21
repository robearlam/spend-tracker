# T015 notes

- Plan advanced; Build committed 024fbdb, validate all reported passing (commit verified via git log).
- Correctness pass (medium): 4 findings, all nit. Passed to QA as carry-forwards to confirm or reject:
  1. repositories/transactions.py:59 whitespace-only search is now ignored.
  2. services/rules.py:323 learn_rule truncates merchant to 255 chars so the rule can never match.
  3. web/routes/transactions.py:254 disabled placeholder option, so a re-saved form posts no category_id.
  4. db/engine.py:24 st_key runs per row in Python, with no index (performance; plan lists this as a known risk).
- QA decisions: 1 and 2 confirmed, Low, non-blocking. 3 rejected (missing category_id raises UnknownCategoryError, 400 "Choose a category"). 4 is a recorded plan risk, not a defect. Verdict: Pass With Minor Issues.

## Follow-ups
- Whitespace-only search is ignored; learn_rule truncates merchant keys over 255 chars so the rule never matches; add a search timing check at 20,000 rows.
