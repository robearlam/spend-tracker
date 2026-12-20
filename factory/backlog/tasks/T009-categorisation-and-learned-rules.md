# T009 — Categorisation, learned rules and the Categories & Rules page
Epic: E3
Milestone: M1
Depends on: T006
Size: L
Priority: 55
Acceptance tests: AT-032, AT-033, AT-034, AT-035, AT-036, AT-037, AT-038

## Summary

Every imported transaction is auto-categorised from starter rules and the user's learned rules. When the user sets a transaction's category the app remembers the merchant, re-categorises the rest of that merchant's unreviewed transactions, and applies the rule to every future import. The Categories & Rules page lists the categories and the rules.

Design: `factory/design/screens/transaction-edit.png`, `categories.png` (list and rules parts)

## Scope

In scope:
- **Starter rules**: `domain/data/starter_rules.toml`, a reviewable data file of well-known global brands and nationally known Australian merchants (examples in the PRD: Netflix, Spotify, Amazon, Uber, Apple, Google, Airbnb, McDonald's, Woolworths, Coles, Aldi, Bunnings, Ampol, Telstra), each with a stable key, keyword and default category. No local, personal, bank or card-issuer entries. Whole-word matching, so `APPLE` matches `APPLE.COM/BILL` and not `PINEAPPLE CAFE`.
- **Categoriser** (`domain/categorisation.py`, pure): learned rules always beat starter rules; among matches the longest keyword wins; a learned rule is either a merchant name (exact match) or a keyword (description contains), stored explicitly as `kind`. `categorised_by` is `starter`, `learned`, `user` or `none`.
- **Tables** via an Alembic revision: `learned_rule`, `starter_rule_setting`.
- **Import**: confirm (T005) now sets category and `categorised_by`; unmatched transactions go to Other with `categorised_by = none`.
- **Edit drawer** (`transaction-edit.png`): opening a transaction row shows a drawer with the category picker (colour dots) and note; changing the category offers the rule (checked by default, keyword shown in mono, editable) and a "Just this once" checkbox. Saving a category: creates the learned rule unless "Just this once"; re-categorises every other transaction with the same merchant that is still in Other or unreviewed (including the rest of the current import); never changes ones the user categorised by hand before.
- **Categories & Rules page** (`/categories`): the categories in order with colour dots, a transactions count, the learned rules (merchant or keyword, category, number of matching transactions, created date, newest highlighted) and the starter rules, with search and source (Starter or Yours). Management actions come in T011 and budgets in M2.
- **Driver**: implement `Site.categories`, `Site.category_options`, `Site.rules`, and `Site.edit_transaction` for `category` and `just_this_once` (the other arguments are added by T012), and fill `TxRow.category`.

Out of scope: adding, renaming, deleting categories and editing or deleting rules (T011), the review list and `couldn't categorise` flag (M2), editing other transaction fields (T012).

## Acceptance Criteria

- [ ] AT-032 to AT-038 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The edit drawer matches `transaction-edit.png` and the list parts of `categories.png` in layout, components and states at desktop and phone width (the `transaction-edit` and `categories` screens move to DELIVERED; budget and management controls from the mockup are added by T011 and M2).
- [ ] Unit tests: whole-word matching (`APPLE.COM/BILL` yes, `PINEAPPLE CAFE` no), learned beats starter, longest keyword wins, disabled starter rules are skipped, a hand-categorised transaction is not re-categorised by a later rule.
- [ ] Learned rules persist across `Site.restart` and are applied to the next import.
- [ ] The starter rules file passes a test that fails on any bank or card-issuer name from `.hygiene-denylist` if present, and the file contains no local merchant names.
- [ ] Routes require login and CSRF.
- [ ] `factory/validate all` passes.

## Notes

- Merchant names come from T005's `domain/merchant.py`; alias handling comes in T012.
- Keep the re-categorise step in a service function so T012 and T011 reuse it.
