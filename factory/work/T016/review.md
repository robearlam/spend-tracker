# QA Review — T016: Flag uncategorised payments and the Review page

Task: T016
Run: RUN-2026-12-21-T016-QA
Base commit: 75777b43bdf232685b733321e45dd7a0860e30fa

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS (5/5). Lint, lint-imports (4 kept, 0 broken), mypy (195 files), build, tests (1465 passed, 30 skipped) and screens (17 passed, 2 skipped for pending F7 insights). No blocking issues. Two Low non-blocking cleanups are listed below.

## Acceptance Criteria Review

- AT-056 passes unchanged: met. `git diff` of `tests/acceptance/test_f05_anomalies.py` shows exactly one deleted line (the skip decorator). `acceptance.toml` flipped to enabled. Test passes in the run.
- `confirm_import` flags in the same unit of work and single commit: met. `services/imports.py` calls `review.flag_batch(session, clock, batch.id)` before the one `session.commit()`. `flag_batch` does not commit. `uncategorised_ids` is one query by `import_batch_id`, filtered to `categorised_by == none` and purchase/refund, with a not-already-flagged guard. Repayments and rule-categorised rows are excluded. An empty list writes nothing (`add_flags` returns early). Unit tests cover these cases.
- `flag` unique per (transaction, code) and cascade: met. Migration 0008 has the `UniqueConstraint` and `ondelete="CASCADE"`. The migration-versus-model comparison test passes, and a new cascade case was added in `tests/integration/test_migrations.py`.
- `/review` login, ordering, paging, card content: met. The route sits behind the app-wide gate. The query orders by date desc then id desc, with a 50 per page limit, and prev/next links use `rel`. The card shows description in mono, merchant, date through the `date` filter, type tag, amount through `money`, category tag and one chip per reason, worded by `domain/anomalies.py`. Integration tests in `test_review_routes.py` cover it.
- Empty state: met. The `All caught up` text, sentence and `Back to dashboard` button match exactly. Compared `factory/screens/review-empty.png`: green circle, outline button, same layout as the mockup's empty state.
- Nav badge: met. The sidebar, the phone drawer and the new 44 px phone top-bar Review link all carry it. It is hidden at 0 and has `aria-label="Review, N to review"`. The count is `count(distinct transaction_id)` joined to unreviewed transactions, the same predicate as the list, so badge equals card count. An integration test asserts this.
- Import-done: met. A warning card shows `N transaction(s) flagged`, one bullet per reason code present and a `Review now` link to `/review`. Otherwise a `Nothing unusual` card. Compared `import-done.png`: layout, colours and bullets match. The heading wording differs from the mockup (`N to review`) by the task's explicit text (plan decision 6).
- `domain/anomalies.py`: met. It has the four codes and `reason_text` / `reason_summary`. The `€150` and `¥150` forms and the `increased`/`decreased` wording are covered by the parametrised unit tests.
- Screens match mockups at 1440 and 390 px: met. Review desktop and phone show the correct header, tab strip, card layout, chips (amber, icon plus text), refund in green with a minus sign, and the badge. Intentional differences are T017 scope: the Reviewed tab, category select, note, Mark reviewed and the rule offer. The phone top bar shows the Review icon with a badge, and the link is 44 px.
- Logs counts and ids only: met. The log line is `Import confirmed: batch %d, %d transactions, %d duplicates skipped, %d flagged`. There is no description text.
- `factory/validate all` passes: met (reproduced above).

## Correctness Pass Findings

1. `web/templating.py` nav count opens a second session during template rendering (stale or locked scenario): **rejected as a defect, noted as a hazard for T017.** `db/engine.py` sets `journal_mode=WAL` and `busy_timeout=5000`, so a second reader session is never blocked by a writer's open transaction and does not hit "database is locked" in the described scenario. The only real exposure is the per-request cache serving a stale count if a later route changes flags and renders the frame in the same request. No such route exists in T016, which adds no POST routes. The build record already flags this for T017 (clear `scope["state"]["review_count"]`).
2. `macros/nav.html` badge uses `text-white` and `text-[10px]`: **spec question, non-blocking.** `text-white` on the amber badge is the exception the design standard names ("white text on the amber nav badge"), so it is accepted and recorded in the decision log. The arbitrary `text-[10px]` size is a minor cleanup (Low, below).
3. `domain/anomalies.py` `_whole` only strips a literal `.00`: **rejected.** `format_money` always renders the symbol as a prefix (`{sign}{symbol}{gap}{digits}`), never a suffix, so a form like `150.00 €` cannot be produced. Zero-decimal currencies skip the strip. `$150.50` correctly stays as is.
4. `services/review.py` `FlagReason(flag.code)` raises `ValueError` on an unknown code: **rejected as a defect, kept as a Low robustness note.** Only the application writes `flag.code`, and only the four enum values are ever written. An unknown code would need a manual database edit or a future downgrade after T018/T019 data exists. This is outside normal use.

## Issues

No blocking issues.

1. **Low, non-blocking: arbitrary font size `text-[10px]`** in `macros/nav.html` (`review_badge` and `review_link`). The design standard wants type sizes from tokens. It doesn't block because the 10 px size is only for the tiny icon-corner badge, and the badge is legible and passes all acceptance criteria. Replace it with a token size, or add one, in a cleanup.
2. **Low, non-blocking: `review_items` calls `FlagReason(flag.code)` without a guard.** An unrecognised stored code would turn `/review` into a 500. It doesn't block because the code can't occur through the app. Skip or generically word an unknown code if T018/T019 want to be defensive.
3. **Low, non-blocking (spec/design note): the per-request unreviewed count cache** is correct for T016, because nothing here mutates flags. T017 must clear `scope["state"]["review_count"]` after changing flags if it renders the frame in the same request (for example an HTMX response that includes the badge). Already recorded in the build record.

## Test Coverage Review

- Every acceptance criterion has a test that would fail without the change:
  - Flagging rules: `tests/unit/test_review_service.py`. It covers purchase, refund and repayment, starter/learned/user rules, a batch with no uncategorised rows, a second batch, idempotence, no commit by `flag_batch` and log content with `caplog`.
  - Wording: `tests/unit/test_anomalies.py`, parametrised over all four codes, three currencies and singular/plural.
  - Routes and badge: `tests/integration/test_review_routes.py`. It covers login redirect, card count equal to badge and aria-label, an absent badge at 0, cascade after deleting an import and a transaction, the empty state, paging, and the import-done flag card and `Nothing unusual`.
  - Migration: cascade case in `tests/integration/test_migrations.py`, plus the existing model comparison.
  - AT-056: enabled, assertions untouched.
- The shared fakes (`FakeClock`, `FakePdfExtractor`) are used. The new and changed tests define no subclass or stand-in of an internal interface. The one direct session update in the "reviewed" test follows the plan's allowance for that setup.
- Earlier acceptance tests: only the one skip decorator changed in `test_f05_anomalies.py`, and no assertion of an active test was weakened.
- `tests/screens/test_screens.py` now renders `review`, `review-empty` and `review-phone` (moved from pending to delivered), and the `import-done` screen shows the flag card.
- No `.github/workflows/` change. No `factory/packs/` stage.
- Nothing was left unrun.

## Follow-ups

Candidate follow-up task (small, optional), for T017 or a cleanup pass:
- Replace `text-[10px]` in the nav badge with a token-backed size.
- Make `review_items` tolerate an unknown flag code, for example by skipping it or using a generic reason.
- When T017 adds flag-changing routes, clear the cached review count in the same request and re-check that the badge equals the card count after Mark reviewed.
