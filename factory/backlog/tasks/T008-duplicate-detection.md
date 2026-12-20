# T008 — Duplicate detection
Epic: E2
Milestone: M1
Depends on: T006
Size: S
Priority: 50
Acceptance tests: AT-030, AT-031

## Summary

Importing the same statement twice, or overlapping statements, adds nothing new, while genuinely identical purchases on the same day are both kept. Skipped duplicates are listed in the preview.

## Scope

In scope:
- **Rule** (PRD F3): transactions with the same original date, original amount and original description are counted; if an upload has N identical rows and the database already has M, the import adds N − M (none when M ≥ N). Description comparison is exact after whitespace normalisation. Comparison is always against the original columns, never the edited ones. The comparison also counts identical rows within the same upload across several files.
- **Pure function** `domain/duplicates.py` with unit tests; the import service uses the `(original_date, original_amount_minor, original_description)` index.
- **Preview**: a "duplicates skipped" section per file listing those rows, a count such as `0 to import`, and a collapsed file section when it has nothing new. The Import button reads "Nothing to import" and is disabled when there is nothing to import.
- **Driver**: fill `Preview.duplicates` and the `0 to import` text.

Out of scope: edits (T012) beyond the fact that comparison uses original values; import history (T013).

## Acceptance Criteria

- [ ] AT-030 and AT-031 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] Unit tests: N versus M for N < M, N = M and N > M; same description with different amounts or dates is not a duplicate; whitespace differences are ignored; identical rows in two files of one upload.
- [ ] The preview duplicates section and the disabled button match `import-preview.png` at desktop and phone width.
- [ ] Integration test: a transaction whose effective values were changed directly in the database is still matched on its original values.
- [ ] `factory/validate all` passes.

## Notes

- The edit flow that makes this matter arrives in T012, whose AT-046 covers re-import after editing.
