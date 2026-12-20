# QA Review — T005: Import: upload, preview and confirm

Task: T005
Run: RUN-2026-12-20-T005-QA
Date: 2026-12-20

## Verdict

Pass With Minor Issues

All 13 criteria are met. `factory/validate all` was re-run by QA: 5/5 pass (574 passed, 68 skipped; screens 7 passed). The issues found are non-blocking.

## Acceptance Criteria Review

1. `Site.upload` and `Site.confirm` work. AT-020 to AT-024 are active and pass. The diff of `tests/acceptance/test_f02_import.py` removes only the five skip decorators, so no assertion changed. Met.
2. The upload page has the drop zone and file picker, a no-JS form, the file list with sizes, "N files selected", and the `Reading N statements…` state (`app.js` submit handler). The browser tests cover it. Met.
3. Validation (`web/uploads.py`, `services/imports.py` `_read_one`): the `%PDF-` header check, the 24-file cap checked before any read, the 10 MB cap counted while streaming in 64 KB chunks, and `NoFilesError`. All return 400 with the message and store nothing, and the route tests cover each. Met.
4. Unreadable handling: `UnreadablePdfError` and zero transactions both give an unreadable file. With no readable file, `preview_id` is None, no `pending_import` row is added, and `/import` is re-rendered. With a mix, a 303 goes to the preview. Met.
5. Preview contents: the stat cards, per-file sections, interpretation panel, row testids, couldn't-read block, and sticky bar. I compared `factory/screens/import-preview.png` with the mockup. The layout matches, apart from the omissions the plan lists (duplicates and so on). Met.
6. `confirm_import` writes one batch and one commit, then 303 to `/import/done/{id}`. Per-month totals come from SQL aggregates. Met.
7. Stored rows: original equals effective, integer minor units, Other category, `categorised_by` is `none`, and the merchant comes from `normalise_merchant`. Met (service unit tests).
8. Expiry, cancel, purge, and double confirm. `_live_pending` checks expiry, and confirm checks the delete rowcount equals 1. Met.
9. Formatting goes through the `money` and `date` filters, with `<time datetime>`. Met.
10. The login gate and CSRF apply to all import routes. Route tests cover both. Met.
11. Logs hold only counts and ids. The `pdfminer` logger is pinned to WARNING, and a caplog test covers log hygiene. Met.
12. Screens: `import-upload.png` was compared with the mockup and matches (the mockup's Flagged column is omitted, as planned). The four screens are in DELIVERED. Met.
13. `factory/validate all` passes. Met.

CI workflows are unchanged. The migration `0004` has the ADR-004 indexes and the migration comparison test passes.

## Correctness Pass Findings

1. Confirmed as a non-blocking issue (Medium). `CsrfMiddleware` buffers up to 241 MB of any form body before the login and CSRF check. This is existing middleware behaviour. Before this task the buffering was unbounded, and the task added the cap (plus a Content-Length pre-check), so it is not a regression. It is a spec question because the 24 x 10 MB + 1 MB cap is a recorded plan decision. A smaller cap for `/login` and `/setup`, with the large cap only for authenticated `/import`, is a worthwhile follow-up. Decision logged.
2. Rejected as a defect (nit, Low). If a later upload raises, the purge DELETE is not committed. It is rolled back with the request session and runs again on the next upload. Nothing is saved wrongly, and nothing depends on the purge.
3. Confirmed as behaviour, but it is the plan's recorded decision that the whole upload is refused on the first invalid file. Spec question, non-blocking. Decision logged.
4. Confirmed (Low). `drop_trailing_code` removes a word from a two-word name when a state code follows, so `COFFEE SHOP NSW` becomes `COFFEE`. This is a heuristic the plan flags as a known risk. It is consistent across months, and T009 and T012 let the user correct names. Non-blocking.
5. Confirmed (Low). The drop handler does not dedupe or cap at 24, and there is no window-level drop guard. The server enforces the 24-file cap with a clear message, and a duplicate file only produces duplicate rows in the preview, which T008 duplicate detection will handle. Non-blocking.
6. Confirmed as design, not a defect (Low). The preview id sits in the URL path. It is a 24-character `token_urlsafe` value, it expires after 60 minutes, and the route needs a login. Logs hold only ids. Rejected as a defect.

## Issues

All non-blocking.

1. Medium, non-blocking: the CSRF body buffering applies the large upload cap to every form post, including unauthenticated ones (`web/middleware.py`, `CsrfMiddleware.__call__`). It is bounded now, where it was unbounded before. Why it doesn't block: no acceptance criterion is broken, and it is a single-user, self-hosted app.
2. Low, non-blocking: the merchant rule drops a word from two-word names before a state code (`domain/merchant.py` `_drop_trailing_code`). Why it doesn't block: it is a known heuristic limit that the user can correct later.
3. Low, non-blocking: the client drop handler has no dedupe or count cap (`web/static/js/app.js`). Why it doesn't block: the server enforces the limit.
4. Low, non-blocking: only the first invalid file is reported, and the earlier files are parsed first. This is plan behaviour.

## Test Coverage Review

- Every criterion has a test that fails without the change: 26 service unit tests, 44 route integration tests, 7 browser tests, the merchant table tests, the formatting tests, the migration test, and AT-020 to AT-024.
- The new tests use `FakePdfExtractor` and `FakeClock`. I found no inline subclass or stand-in of an internal interface in the new or changed acceptance tests.
- The earlier acceptance contract is intact: only skip decorators were removed.
- Gap (Low): no test covers the middleware cap at its real size. The build record says it is tested by lowering the constant.

## Follow-ups

Candidate follow-up task: tighten request-body limits and polish uploads.
- Use a small body cap for non-import form posts, and the large cap only for authenticated `POST /import`.
- Dedupe and cap at 24 in the drop handler.
- Revisit the two-word state-code rule in `normalise_merchant`.
- Report every invalid file in one message.
