# T007 — Column check, statement layouts and totals check
Epic: E2
Milestone: M1
Depends on: T005, T006
Size: M
Priority: 45
Acceptance tests: AT-025, AT-026

## Summary

The import preview lets the user correct how the reader interpreted the statement, and remembers the correction for the next statement with the same column headers. It also warns when the extracted totals do not match the totals printed on the statement.

Design: `factory/design/screens/import-preview.png` (interpretation panel and warning states)

## Scope

In scope:
- **Column check**: the preview shows which date column was used, whether a balance column was found and how credits were marked, with two corrections: swap to the other date column, and mark that there is no balance column. A correction re-reads the same parsed document (so the PDF need not be uploaded again; the extracted lines are held with the pending import) and updates the preview.
- **Statement layouts**: `statement_layout` table (header signature, date column choice, has-balance flag) via a new Alembic revision. A correction stored on confirm is matched on the next upload by the normalised header row text; when a layout matches it overrides the reader's defaults. With no header row found nothing is stored or matched (intake ambiguity 4).
- **Totals check**: when the reader finds a recognisable purchases or credits total, the preview compares it with the extracted sum and shows `Extracted purchases $1,180.20 don't match the statement's $1,195.20: some lines may have been missed`. The import can still be confirmed.
- **Driver**: implement `Site.swap_date_column`, and fill `Preview.date_column` and `Preview.warnings`.

Out of scope: duplicate detection (T008).

## Acceptance Criteria

- [ ] AT-025 and AT-026 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The preview's interpretation panel and warning match `import-preview.png` in layout, components and states at desktop and phone width.
- [ ] Integration tests: a correction made on one file does not change another file in the same upload with different headers; a stored layout is applied on the next upload; with no header row nothing is stored; the totals warning appears for purchases and for credits and not when they match.
- [ ] Unit tests for the layout signature (whitespace and case normalisation) and for totals detection on the three layouts.
- [ ] Routes require login and CSRF.
- [ ] `factory/validate all` passes.

## Notes

- The reader (T004) already returns the interpretation, signature and totals; this task wires them into the preview and persistence.
- Intake ambiguity 3: a stored layout wins over the "earlier of two dates" default.
