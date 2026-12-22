# Increment Plan — Increment 4

Date: 2026-12-22

## Overview <!-- required -->

One new milestone, M6 "Hide transactions", in one epic (E14) and three tasks, in order. T040 adds the hidden state (revision `0011`), excludes hidden rows from every visible-only query with the equivalence test, and gives the first control, **Hide** in the edit drawer, so no build can hide a row that is still counted. T041 adds Hide, Hide all, per-row Hide and Undo to the Review page. T042 adds **Show hidden** and **Unhide**. The design is ADR-011 and the amended ADR-009.

`factory/design/` has no mockup for any of the new controls or the hidden view, so tasks name no mockup and follow the design standard and existing components.

## Acceptance Test Changes <!-- required -->

- **New:** AT-109 to AT-118 (M6, T040) in `tests/acceptance/test_f06_hidden_not_counted.py`; AT-119 to AT-123 (M6, T041) in `test_f05_hide_review.py`; AT-124 to AT-128 (M6, T042) in `test_f06_hidden_view.py`.
- **Superseded:** None.

Test support: `tests/support/site.py` gains `HideToast` and the driver methods for hiding, the hidden view, the export and the import-done spend. They are written against ADR-011's routes and fields. The page contract they read is in each task. No new fake is needed.

## Tasks <!-- required -->

- T040: hidden transactions are counted nowhere, with Hide in the edit drawer (L).
- T041: Hide, Hide all and Undo on the Review page (M), after T040.
- T042: Show hidden and Unhide (M), after T041.

Nothing is carried over.
