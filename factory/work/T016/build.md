# Build Record — T016: Flag uncategorised payments and the Review page

Task: T016
Run: RUN-2026-12-21-T016-BUILD

## Summary

Implemented the plan's slices in order. `confirm_import` now calls `review.flag_batch` before its single commit, flagging every purchase or refund with `categorised_by == "none"` as `uncategorised`. New `flag` table (migration 0008), `domain/anomalies.py` (reason codes and wording), `db/repositories/flags.py`, `services/review.py`, a `/review` page with cards, reason chips, empty state and 50-per-page paging, an amber unreviewed-count badge in the sidebar, drawer and a new phone top-bar Review link, and the import-done flag card or `Nothing unusual` card. AT-056 is on and passes unchanged.

Deviations, all small:
- `ReviewItem.reasons` is a tuple of `Reason(code, text)` rather than plain strings, because the chip icon depends on the code.
- `batch_flag_summary` uses two small queries (grouped counts per code, plus a distinct total) rather than one, since a transaction with several reasons must count once in the total.
- Added `REVIEW_PAGE_SIZE = 50` to `domain/thresholds.py` (every tunable lives there).
- `empty_state` gained an optional `tone="ok"` (green circle, outline button); existing callers are unchanged.
- Card description is shown as printed (no CSS uppercase transform). Merchant sits on its own muted line.

## Files Changed

New: `src/spend_tracker/domain/anomalies.py`, `services/review.py`, `db/repositories/flags.py`, `db/migrations/versions/0008_create_flag.py`, `web/routes/review.py`, `web/templates/review/index.html`, `web/templates/review/_card.html`, `tests/unit/test_anomalies.py`, `tests/unit/test_review_service.py`, `tests/integration/test_review_routes.py`.

Changed: `db/models.py` (Flag), `domain/thresholds.py`, `services/imports.py` (one call, log line), `app.py`, `web/templating.py` (`unreviewed_count` global, cached per request), `web/routes/imports.py`, `web/templates/frame.html`, `macros/nav.html`, `macros/tags.html` (`reason_chip`), `macros/icons.html` (trend-up, plus, repeat), `macros/empty_state.html`, `imports/done.html`, `tests/support/site.py` (`review_items`, `review_count`), `tests/screens/test_screens.py`, `tests/integration/test_migrations.py`, `tests/acceptance/test_f05_anomalies.py` (skip decorator removed only), `factory/backlog/acceptance.toml`.

No CI changes.

## Validation Evidence

- `factory/validate all`: PASS (5/5)
  - lint: PASS (ruff, format, lint-imports 4 kept 0 broken, bandit, hygiene clean)
  - typecheck: PASS (mypy, 195 files)
  - build: PASS
  - test: PASS, 1465 passed, 30 skipped
  - screens: PASS, 17 passed, 2 skipped (insights, pending F7)
- One earlier lint failure (import order, two long lines) was fixed with ruff before the final run.
- Screens `review`, `review-empty`, `review-phone` and `import-done` compared with the mockups. Differences by design: no Reviewed tab, no category/note/mark-reviewed controls (T017), no "Categorised automatically" row, import-done heading reads `N transactions flagged`.

## Acceptance Tests Enabled

- AT-056 `test_f05_uncategorised_transaction_is_flagged`: skip decorator removed, `enabled = true` in `factory/backlog/acceptance.toml`. Passes.

## Standards Additions

- `data-testid` values: `review-card` (with `data-id`), `review-reason` (with `data-code`), `review-count`, `to-review-count`, `flag-card`, `flag-line`, `nothing-unusual`.
- Jinja global `unreviewed_count()`; route `/review` (`?page=N`); table `flag`.
- Nav badge uses `text-white` on `bg-ui-warning` (the plan's allowed exception).

## Assumptions and Follow-ups

- The per-request count cache means T017 routes that change flags and then render the frame in the same request must clear `scope["state"]["review_count"]`.
- A transaction later edited to type repayment keeps its flag (T017 to handle).
- Phone top-bar Review link is 44 px; no other interactive controls exist on cards yet.
