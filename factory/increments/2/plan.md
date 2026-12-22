# Increment Plan — Increment 2

Date: 2026-12-22

## Overview <!-- required -->

One new milestone, M4 "Review by merchant", in one epic (E11) and two tasks run in order. T035 delivers the group card with its save, paging and in-place updates. T036 adds group Undo, including the kept flags that let transactions come back. The design is ADR-009. No migration or stack change.

## Acceptance Test Changes <!-- required -->

- **New:** AT-082 to AT-088 (M4, T035) and AT-089 (M4, T036), all in `tests/acceptance/test_f05_review_groups.py`.
- **Superseded:** None.

The new tests use driver methods added to `tests/support/site.py` (`review_pages`, `review_mark_reviewed_and_undo`). T035 also changes how `review_items` and `review_update` work, without changing what they return, so AT-060 keeps passing unedited.

## Tasks <!-- required -->

- T035: group cards on the Review page and reviewing them together (L).
- T036: Undo puts a whole reviewed group back (M), after T035.

Nothing is carried over.
