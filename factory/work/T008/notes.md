# T008 notes

- Plan: approved as written. Decisions: first M of N identical rows skipped; cross-file rows in one upload are not de-duplicated against each other (PRD formula, literal).
- Build: commit 413e164, validate all passed (832 passed, 52 skipped). Four existing tests re-uploaded the same statement; their data was changed, not the rule.
- Correctness pass: 4 findings (2 important, 2 nit), all passed to QA to confirm or reject:
  1. duplicates.py:14 — key omits transaction type, so a refund can match a purchase.
  2. imports.py:314 — rows repeated across files in one upload are not de-duplicated (contradicts the plan decision; QA to check against PRD).
  3. imports.py:612 — confirm re-classifies against live DB, not the preview (nit).
  4. transactions.py:133 — description truncation at 512 chars (nit).
- Not verified: duplicates block and phone width in the mockup (Build said unchecked).

## Follow-ups
QA verdict: Pass With Minor Issues. Findings 1 and 2 are spec questions (PRD F3 defines the rule as date, amount, description), non-blocking; 3 and 4 rejected.
- Add a duplicates scenario to the screens seed so import-preview.png shows the duplicates block and pills.
- Get a PRD ruling on (a) whether transaction type is part of the duplicate key (refund vs purchase) and (b) cross-file overlap within one upload.
- Optional: build the mockup's "identical purchase · both kept" note.
