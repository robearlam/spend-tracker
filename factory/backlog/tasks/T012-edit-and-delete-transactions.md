# T012 — Edit and delete transactions, merchant aliases
Epic: E4
Milestone: M1
Depends on: T008, T009, T010
Size: L
Priority: 80
Acceptance tests: AT-045, AT-046, AT-047, AT-048, AT-049

## Summary

The user can correct a transaction's date, amount, type, merchant name, category and note, revert it, and delete it. Reports use the edited values; duplicate detection keeps using the originals. Renaming a merchant can apply to all of its transactions and to future imports through an alias.

Design: `factory/design/screens/transaction-edit.png`, `transactions.png`, `transactions-phone.png`

## Scope

In scope:
- **Edit drawer** (extends T009's): date, amount (positive number), type (purchase, refund, repayment), merchant name, category, note. The description is read-only, as printed. Edited transactions show an `Edited` marker; hover or open shows the original imported values; a "Revert to original" button restores them.
- **Effect**: dashboards, charts and the transactions list use the effective values (moving a date into another month moves it in the monthly totals). Duplicate detection (T008) still compares against the original date, amount and description, so re-importing an edited statement lists the edited transaction as a duplicate and keeps its edits.
- **Merchant rename**: changing the merchant name asks `Rename all N transactions from X, and future ones, to "Y"?` with Yes and `Just this transaction`. Yes stores a `merchant_alias` (Alembic revision), renames every transaction with that merchant, applies the alias on future imports (the importer in T005 gains an alias lookup), and makes any learned rule for that merchant follow the new name. "Just this transaction" changes only that one. Aliases are listed with a delete button on the Categories & Rules page.
- **Delete**: any transaction, after confirmation; it disappears from all reports. Re-importing its statement brings it back.
- **Driver**: complete `Site.edit_transaction` (`date_`, `amount`, `kind`, `merchant`, `rename_all`, `note`), `Site.rename_merchant_prompt`, `Site.delete_transaction`, and fill `TxRow.id`, `edited`, `original`, `note`.

Out of scope: import-level deletion (T013), review flags and notes on the review page (M2).

## Acceptance Criteria

- [ ] AT-045 to AT-049 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The drawer, the `Edited` marker with the original values, the rename question, and the delete confirmation match `transaction-edit.png`, `transactions.png` and `transactions-phone.png` in layout, components and states at desktop and phone width (a full-screen sheet on phones).
- [ ] Unit tests: edit and revert round trip; changing the type moves a transaction in or out of spend; a rename with an alias applies to a later import; rename followed by a learned-rule lookup.
- [ ] Integration tests: every route needs login and CSRF; an amount that is zero, negative or not a number is refused with a message; a date outside a sane range is refused.
- [ ] A browser test covers the drawer (Esc closes it, focus returns to the row).
- [ ] `factory/validate all` passes.

## Notes

- Keep original and effective columns separate as in ADR-004; never rewrite `original_*`.
- The alias is applied after merchant normalisation, before rules are matched, so a learned rule keyed on the new name still fires.
