# T005 — Import: upload, preview and confirm
Epic: E2
Milestone: M1
Depends on: T002, T004
Size: L
Priority: 25
Acceptance tests: AT-020, AT-021, AT-022, AT-023, AT-024

## Summary

The user uploads one or more statement PDFs, sees a preview of what the reader found per file, and confirms to save the transactions. Nothing is saved before the confirm, and the PDFs are never kept.

Design: `factory/design/screens/import-upload.png`, `import-preview.png`, `import-error.png`, `import-done.png`

## Scope

In scope:
- **Upload page** (`/import`): drop zone and file picker, up to 24 PDFs of 10 MB each (checked while reading), only PDFs accepted by content (`%PDF-` and pdfplumber opens it), a spinner and "Reading N statements…" state. Errors for too many or too large files.
- **Preview** (per file): transactions to import (date, description as printed, merchant name, amount, type Purchase, Refund or Repayment), lines it could not read, and how the reader interpreted the statement (which date column, whether a balance column was found, how credits were marked). A file that cannot be read shows `Couldn't read any transactions from this PDF` inside its own section while the other files can still be imported; if nothing can be imported the primary button is disabled. A sticky bar with Cancel and `Import N transactions`.
- **State between preview and confirm**: `pending_import` table (ADR-004; payload JSON of the parsed rows, expires after an hour, expired rows purged on each upload). PDF bytes are dropped after parsing.
- **Confirm**: saves all files' rows in one go as one `import_batch` (file names, statement period, imported count), into the `transaction` table with the original columns (date, amount, description, type) and the effective columns (initially equal), merchant name from `domain/merchant.py` (normalisation rules of PRD F4: upper-case, strip processor prefixes, trailing store and reference numbers and trailing location, collapse spaces), and category Other. The done page shows the summary and the spend added per month. The review-flag card of the mockup is a hook for M2 and is omitted.
- **Merchant names**: `domain/merchant.py` with unit tests for the PRD's three examples and the processor prefixes it lists.
- **Alembic revision** for `import_batch`, `transaction` (indexes of ADR-004) and `pending_import`.
- **Driver**: implement `Site.upload` (multipart, reads the preview into `Preview` and `TxRow` through `data-testid` attributes: `tx-row`, `description`, `merchant`, `amount`, `kind`, `category`, and `<time datetime>` for dates, plus a `date-column` element and `warning` elements), and `Site.confirm`.

Out of scope: duplicate detection (T008), the column override and totals warning (T007), the transactions list (T006), categorisation beyond Other (T009).

## Acceptance Criteria

- [ ] AT-020, AT-021, AT-022, AT-023 and AT-024 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The four import screens (`import-upload`, `import-preview`, `import-error`, `import-done`) match their mockups' layout, components and states at desktop and phone width, apart from the review-flag card on `import-done` (M2). Their entries in `tests/screens/test_screens.py` move to DELIVERED, seeded through a new `Builders.seed_design_dataset()`.
- [ ] Integration tests: a non-PDF with a `.pdf` name is refused; 25 files and an 11 MB file are refused; upload and confirm routes redirect when logged out and return 403 without CSRF; a confirm of an expired or unknown preview shows a clear message and saves nothing; cancelling saves nothing.
- [ ] Amounts are stored as integer minor units (`*_minor`) and shown through `domain/money.py` in the account's currency and date format.
- [ ] Logs contain no descriptions, amounts or file contents (tested for the import path).
- [ ] `factory/validate all` passes.

## Notes

- Parse files one at a time to keep memory down (up to 24 files); only parsed rows are kept in `pending_import`.
- The preview is a normal form post that works without JavaScript; HTMX enhances it.
- Categories exist since T001 (13 defaults); until T009 every imported transaction is in Other.
