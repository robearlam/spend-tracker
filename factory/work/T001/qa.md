# QA Review — T001: First-run account creation and CSRF

Task: T001
Run: RUN-2026-12-20-T001-QA
Base commit: 4842e4e8b26bd8496698676d3052e0d7e674aef4

## Verdict

Pass With Minor Issues

I reproduced `factory/validate all`: PASS 5/5. Lint reports 4 import contracts kept, mypy strict is clean, and tests give 171 passed and 77 skipped (pending tasks). Screens gives 2 passed (`create-account`, `dashboard-empty`). No blocking issue was found. The non-blocking issues are listed below, with one follow-up task.

## Acceptance Criteria Review

| Criterion | Evidence | Result |
|---|---|---|
| AT-002 fresh install redirects to `/setup`, then `/setup` is 404 | `SetupGateMiddleware` in `web/middleware.py`; `GET /setup` and `POST /setup` raise 404 once an account exists. The decorator was deleted and the assertions are unchanged (diff checked). Test passes. | Met |
| AT-006 date format follows the currency (browser) | `static/js/app.js` with the `data-*` hooks; decorator deleted only; passes (Chromium ran in validate). | Met |
| AT-008 short password refused | `services/auth._validate` gives `Password must be at least 12 characters`, status 400, no account. | Met |
| AT-009 mismatched confirmation refused | `Passwords don't match`, status 400, no account. | Met |
| 1 CSRF 403 without a valid token; GET and HEAD need none | `CsrfMiddleware` and `web/csrf.py`; `tests/integration/test_csrf.py` covers missing, wrong, unsigned, tampered, other-secret, header and form paths, and PUT, PATCH and DELETE. | Met |
| 2 `hx-headers` on `<body>` | `base.html` change; covered in test_csrf. | Met |
| 3 argon2id, 0600 secret file, env override, no secret in logs | `auth.py` uses `PasswordHasher()` (argon2id); `load_secret_key`; `test_secret_key.py`; caplog test in `test_setup.py`. See issue 1 on the file-creation race. | Met |
| 4 13 default categories in PRD order, one `is_other` | `create_account` inserts them; migration `0002`; unit tests. | Met |
| 5 form fields, labels, AUD preselected, 400 with hints, passwords not echoed | `routes/setup.py`, `macros/field.html`, `test_setup.py`. | Met |
| 6 and 7 money and date unit tests | `test_money.py`, `test_currencies.py`, `test_dates.py`. | Met |
| 8 screen matches `create-account.png` at 1440 px; 390 px no overflow | I read `factory/screens/create-account.png` next to the mockup. Brand, card, lead text, info panel, field styling, button and footer match. The extra Currency and Date format fields are required by the design standard. The mockup shows demo values and a focus state, and it centres vertically, while the build is top-aligned because the card is taller. These are small differences. The 390 px check is in `test_setup_browser.py` and passes. | Met |
| 9 `factory/validate all` | Reproduced, PASS 5/5. | Met |

Contract check on earlier tests. `test_health.py` and `test_browser_frame.py` now create an account first, which the plan allows. In the frame test the console listener is registered after account creation, because `/login` is a 404 until T002. The dashboard assertions are unchanged (see issue 8). No active acceptance assertion was weakened. `.github/workflows/` is untouched.

## Correctness Pass Findings

1. Secret key file race and empty file (config.py:36-42). **Confirmed, non-blocking (Medium).** The reader path returns `read_text().strip()` with no empty check. If a second process runs between `O_EXCL` creation and the write, or a crash or full disk leaves a zero-byte file, the key is `""`. HMAC with an empty key can be computed by anyone, so CSRF tokens become forgeable. It is outside normal use, because the key is loaded once at start-up of a single-process self-hosted app and the window is microseconds. See issue 1.
2. `create_account` check-then-insert (auth.py:68). **Partly confirmed, non-blocking (Low).** Two accounts cannot result. `category.name_key` is unique and the account and categories are committed in one transaction, so the losing request rolls back. It would surface as an unhandled `IntegrityError` (500) on a one-time, concurrent double-submit. See issue 2.
3. Unbounded body read in `CsrfMiddleware` (middleware.py:51-60). **Confirmed, non-blocking (Medium).** `_read_body` buffers the whole form body before the token is checked. Requests that carry an `X-CSRF-Token` header skip this path. The plan's Risks section already records the buffering concern, for T005. The app is self-hosted and single user, so the harm is limited to a memory spike. See issue 3.
4. No maximum password length. **Confirmed, non-blocking (Low).** The only bound is the request body size, which ties it to finding 3. See issue 4.
5. Setup redirects to `/login`, a 404 until T002. **Rejected as a defect.** It is planned (Risks section, Decision 12) and recorded in the build.
6. Hard-coded 12 in `app.js` and the template hint; JS counts UTF-16 units, the server counts code points. **Confirmed, non-blocking (Low).** The hint is cosmetic and the server check is authoritative. A password with astral characters could show a "valid" tick while the server refuses it with the correct message. See issue 5.
7. `allow_indirect_imports = true` on the web contract. **Spec question, non-blocking.** Plan Approach item 6 and Decision 3 authorise it, and direct web imports of `db`, `pdf` and `sqlalchemy` are still forbidden (lint-imports: 4 kept). Resolution is in the decision log. Build's own build-time decision matches it. See issue 6.

## Issues

Blocking: none.

Non-blocking:

1. **Medium.** `config.load_secret_key` accepts an empty existing key file and creates the file non-atomically. Not blocking because it needs a crash or race within a window of microseconds. Fix: write to a temp file in the data dir, then `os.link` or `os.replace` it, and treat an empty value as missing.
2. **Low.** A concurrent double-submit to `/setup` can return a 500 instead of a 404 (the integrity error is not caught). No duplicate account is possible. Not blocking because it is a rare one-time edge case. Fix: catch `IntegrityError` in `create_account`, roll back and raise `AccountExistsError`.
3. **Medium.** `CsrfMiddleware` buffers an unlimited form body before checking the token. Not blocking because it is edge-case abuse on a self-hosted single-user app, and the plan names it for T005. Fix: cap the buffered size and return 413 or 403 beyond it.
4. **Low.** No `MAX_PASSWORD_LENGTH` in `thresholds.py`. Not blocking because it is outside normal use and the PRD sets no maximum.
5. **Low.** The password hint in `app.js` and the template hard-codes 12 and counts UTF-16 units, so it differs from the server for astral characters. Not blocking because the server is authoritative.
6. **Low (spec question).** `allow_indirect_imports = true` loosens the "web never touches the database" contract to a direct-imports rule. AGENTS.md describes it more strongly. Not blocking because the plan authorised it. Consider updating the AGENTS.md wording.
7. **Low.** The success redirect points at `/login`, a 404 until T002. Not blocking because it is planned.
8. **Low.** The browser frame test registers its console listener after account creation, so the post-setup 404 console error is not covered. Not blocking because the plan allows adjusting the setup of this test and the dashboard assertions are intact. Revisit once T002 delivers `/login`.

## Follow-ups

Candidate follow-up task, "Harden setup and secret key handling": do issues 1 to 5 together. Write the secret key atomically and reject an empty key. Catch `IntegrityError` in `create_account`. Cap the form body read in `CsrfMiddleware`. Add `MAX_PASSWORD_LENGTH` to `thresholds.py`, and pass the minimum length to the JS from the template. Pair it with T005, which already has to revisit the body buffering for multipart uploads. Fold issue 8 into T002.

## Test Coverage Review

- Every acceptance criterion has a test that would fail without the change. AT-002, AT-006, AT-008 and AT-009 are active acceptance tests. CSRF has the broadest coverage (`test_csrf.py`, 212 lines). The setup route is covered by `test_setup.py` (257 lines) and the browser test. The service, secret key, money, dates, currencies and categories each have unit tests.
- All acceptance tests use the shared `Site` and `page` drivers. No new test defines its own subclass or stand-in of an internal interface, so the D-044 bar is not triggered.
- Gaps, none blocking:
  - There is no test for the empty-secret-key-file case (issue 1).
  - There is no test for a concurrent `/setup` submit (issue 2).
  - There is no oversized-body test (issue 3).
- Checks not run: none. Chromium ran, so the browser tests were executed.
