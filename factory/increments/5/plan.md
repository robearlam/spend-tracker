# Increment Plan — Increment 5

Date: 2026-12-24

## Overview <!-- required -->

One new milestone, M7 "Faster reviewing and bulk changes", in three epics (E15 to E17) and six tasks. The continuous Review list (T043) comes first because it carries the most uncertainty, and Delete on the cards (T044) builds on its whole-list save comparison. On the Transactions page the timeframes (T045) come first, then selection with bulk category (T046), then both kinds of delete (T047), which reuses T044's `delete_visible` and T046's selection. The favicon and caption fix (T048) is independent. The design is ADR-012, ADR-013 and the amended ADR-005, ADR-009 and ADR-011.

`factory/design/` has no mockup for any new control, so tasks name no mockup and follow design standard section 7 and the existing components.

## Acceptance Test Changes <!-- required -->

- **New:** (all M7)
  - AT-129 to AT-132, T043, `tests/acceptance/test_f05_review_scroll.py`
  - AT-133 to AT-139, T044, `test_f05_review_delete.py`
  - AT-140 to AT-145, T045, `test_f06_timeframes.py`
  - AT-149 to AT-151, AT-153 and AT-154, T046, `test_f08_bulk_changes.py`
  - AT-146 to AT-148 (`test_f08_row_delete.py`), AT-152 and AT-155 (`test_f08_bulk_changes.py`), T047
  - AT-156 (`test_f01_favicon.py`) and AT-157 (`test_f06_dashboard_caption.py`), T048
- **Superseded:** None.

Test support: `tests/support/site.py` gains `ReviewLoad`, `DeleteQuestion`, `ListView` and the driver methods for the new pages, written against ADR-012 and ADR-013; `html.py` gains `hidden_fields` and `link_tags`; `builders.py` gains the 60-purchase data set; `browser.py` gains the `live_site` fixture. The page contract the driver reads is in each task. No new fake is needed.

## Tasks <!-- required -->

- T043: Review loads continuously (L).
- T044: Delete on the Review cards (M), after T043.
- T045: timeframes on the Transactions page (L).
- T046: select rows and assign a category in bulk (L), after T045.
- T047: delete from a row and in bulk (M), after T044 and T046.
- T048: favicon and dashboard caption (S).

Nothing is carried over.
