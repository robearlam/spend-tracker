# T030 notes

- Build: commit 406f927, validate all 5/5. No src/ changes; AT-080/081 pass unmodified.
- Correctness pass (medium): 4 findings, all nits, passed to QA as carry-forwards:
  1. test_f10_releases.py:18 `PENDING_VERSION` now unused (dead constant).
  2. test_version_metadata.py:12 compares pyproject to installed metadata; fails after a bump until re-sync.
  3. test_f10_releases.py:94 upgrade acceptance test restarts an already-head DB; real upgrade covered only by integration/test_upgrade.py.
  4. test_upgrade.py:32 seed SQL coupled to schema at revision 0004.
  QA decision: Pass With Minor Issues. #1 confirmed (nit), #4 partly confirmed (low), #2 and #3 rejected (deliberate per plan).

## Follow-ups
- Remove unused `PENDING_VERSION` constant in tests/acceptance/test_f10_releases.py.
