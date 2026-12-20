# QA Review — T008: Duplicate detection

Task: T008
Run: RUN-2026-12-20-T008-QA
Date: 2026-12-20

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test 832 passed / 52 skipped, screens 10 passed / 9 skipped). No blocking issues. Two spec questions and two small gaps are recorded as non-blocking.

## Acceptance Criteria Review

- AT-030 and AT-031 enabled by deleting the skip decorators only. `git diff` of `tests/acceptance/test_f03_duplicates.py` shows removed decorators, the unused `pytest` import and the `PENDING` constant; assertions are untouched. Both pass. Met.
- N/M rule (`max(N-M,0)` imported, `min(N,M)` skipped, N counted across files): `duplicate_flags` in `domain/duplicates.py` and `_classify` in `services/imports.py`. Unit tests in `tests/unit/test_duplicates.py` and the service tests. Met.
- Only `original_*` columns used: `original_row_counts` reads only those; integration test `test_duplicates_match_on_original_values_even_after_the_row_was_changed`. Met.
- Preview: "Duplicates skipped · N" block, `N duplicate(s)` pill with the singular, `0 to import` pill, collapsed section, "duplicates skipped" stat card (four-column grid) are all in the templates. Integration tests at `test_import_routes.py` lines 959 and 979 cover them. Met. The visual match is only partly verified; see Test Coverage Review.
- "Nothing to import" disabled button: still driven by `to_import_count`, which sums `file.rows` (now duplicate-free). Covered by an integration test. Met.
- Confirm re-classifies, stores `imported_count` and `duplicate_count`, raises `NothingToImportError` when all rows are duplicates (`confirm_import`; tests at lines 644 and 1021). Met.
- Totals warnings still use all extracted rows: the payload stores raw rows and warnings are copied through `_classify`; unit test `test_a_totals_warning_counts_the_duplicate_rows_too`. Met.
- `factory/validate all` passes. Met (reproduced).

## Correctness Pass Findings

1. `domain/duplicates.py:14`, key has no transaction type. Not a defect against the spec: PRD F3 (line 137) defines the rule as "same date, amount and description", and the plan followed it. The scenario (a refund matching a stored purchase of the same amount, date and description) is possible but rare. Resolved as a spec question, non-blocking, with a decision logged.
2. `services/imports.py:314`, overlap across files in the same upload. The PRD formula is N in the upload against M in the database. Neither AT-030 nor AT-031 needs cross-file de-duplication, and AT-031 requires identical rows to be kept. The plan recorded this as deliberate. Spec question, non-blocking, with a decision logged. Overlapping statements imported one after another are handled correctly.
3. `services/imports.py:612`, confirm re-classifies against the live DB. Rejected as a defect. The plan chose this so a stale preview cannot double-add, and an all-duplicate confirm raising `NothingToImportError` is an acceptance criterion.
4. `transactions.py:133`, long descriptions. Confirmed there is no truncation in `services/imports.py`, `pdf/` or `domain/` (no `[:512]` or `512` slicing). SQLite does not enforce `String(512)` length, so the stored value equals the original and matches. Rejected, not reproducible.

## Issues

1. Low, non-blocking: the key ignores the transaction type (carry-forward 1). A refund could be hidden as a duplicate of an equal purchase. Does not block because it is the PRD's literal rule and a recorded decision. Candidate for a PRD clarification.
2. Low, non-blocking: identical rows in two files of one upload both import when the DB has none (carry-forward 2). Does not block because it follows the PRD formula, the plan and the decision log.
3. Low, non-blocking: the screens dataset has no duplicates, so the rendered `import-preview.png` does not show the "Duplicates skipped" block, the `N duplicates` pills or the collapsed `0 to import` section. Does not block because the markup is covered by integration tests and follows the same structure as the To import block; a mismatch is unlikely to break an acceptance criterion.
4. Low, non-blocking: the mockup's "identical purchase · both kept" note is not built. The plan scoped it out and the PRD does not require it.

## Test Coverage Review

- Domain: table-driven unit tests for N<M, N=M and N>M, differing amount and date, and whitespace and case handling.
- Service: second preview all-duplicates, partial overlap in both directions, cross-file counting, stored `imported_count` and `duplicate_count`, corrections on a preview with duplicates, totals warning. These would fail without the change.
- Integration: HTML for repeat upload, singular pill, original-column matching, confirm of a preview that became all-duplicates.
- Acceptance: AT-030 and AT-031 use the shared `site` driver; no new stand-ins or subclasses of internal interfaces were introduced. Earlier acceptance assertions are not changed.
- Four existing non-acceptance tests had their data changed (a different merchant word on the second upload) so they no longer re-import duplicates; the rule was not weakened.
- Screen comparison: `factory/screens/import-preview.png` against `factory/design/screens/import-preview.png`. The layout, four stat cards, header and footer match. Only the no-duplicates state is rendered. I did not verify the duplicates block layout visually at 1440 px, and there is no phone mockup for this screen, so the 390 px layout was not verified either (the responsive classes are present in the template).
- No `.github/workflows/` change.

## Follow-ups

Candidate follow-up task: (a) add a duplicates scenario to the screens seed so the duplicates block, pills and collapsed state are rendered and compared at 1440 and 390 px; (b) decide with the PRD owner whether the duplicate key should include the transaction type and whether rows repeated across files in one upload should be de-duplicated; (c) optionally build the "identical purchase · both kept" note.
