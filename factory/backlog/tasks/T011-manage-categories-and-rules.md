# T011 — Manage categories and rules
Epic: E3
Milestone: M1
Depends on: T009, T010
Size: M
Priority: 70
Acceptance tests: AT-039, AT-040, AT-041, AT-042, AT-043

## Summary

Categories are the user's own: they can add, rename, recolour, reorder and delete them, and manage the learned and starter rules, without losing or silently rewriting history.

Design: `factory/design/screens/categories.png`

## Scope

In scope:
- **Add**: name unique case-insensitively, 1 to 40 characters (`A category called "Groceries" already exists`), a colour from the palette pre-chosen so it can be skipped. A new category appears in every picker and chart.
- **Rename and recolour**: transactions, rules and charts follow, including past months. Other cannot be renamed or deleted: the buttons are disabled with the reason `Other is used for transactions that don't match a rule`.
- **Delete**: a confirm dialog `Move 42 transactions and 3 rules from "X" to: [Other ▾]` pre-selecting Other, moving transactions, learned rules and starter-rule overrides; budgets are removed (the budget table arrives in M2, so this task only leaves a documented hook). A starter rule never re-creates a deleted category. Rule 5 of Feature 7 (M2) still finds fees by keyword, so no code here may assume Fees & Interest exists.
- **Reorder** by drag and drop (browser test), the order used in lists, menus and legends.
- **Rules**: edit a learned rule's category or keyword and delete it; turn a starter rule on or off. Editing a category or keyword always asks `Also re-categorise the N past transactions it matches?` with Yes and `No, only future imports`; nothing in the past changes without Yes. Reuse the service function from T009.
- **Driver**: implement `Site.add_category`, `Site.rename_category`, `Site.delete_category_prompt`, `Site.delete_category`, `Site.category_controls`, `Site.category_colours`.

Out of scope: budgets (M2), merchant aliases (T012 adds their list to this page).

## Acceptance Criteria

- [ ] AT-039 to AT-043 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The categories page matches `categories.png` (management controls, delete dialog, disabled Other, newest rule highlighted) at desktop and phone width, apart from the budget inputs (M2).
- [ ] A browser test covers drag-and-drop reorder and the delete dialog (Esc closes it and focus returns to its trigger).
- [ ] Integration tests: every route needs login and CSRF; deleting to a category that no longer exists is refused; an edited rule asks before touching history and changing nothing on "No".
- [ ] Unit tests for the name rules (case-insensitive uniqueness, 1 to 40 characters, trimming) and for the move and re-categorise service.
- [ ] `factory/validate all` passes.

## Notes

- Category deletion must run in one database transaction so a failure leaves nothing half moved.
