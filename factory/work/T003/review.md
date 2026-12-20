# QA Review: T003

Task: T003 (Settings, change password and forgotten password)
Run: RUN-2026-12-20-T003-QA
Base: 424da28

## Verdict

Pass With Minor Issues

I re-ran `factory/validate all`. All 5 checks pass: lint (4 import contracts kept), mypy strict, build, test (653 passed, 63 skipped, 0 failed) and screens (8 passed). The issues below are non-blocking.

## Acceptance Criteria Review

1. **Settings page and cards.** Met. `settings/index.html` renders About, Display, Export, Change password and Session in that order, with the frame's Settings item active. The version is `v<version>`, and the Database row shows `No transactions yet` when empty. Covered by `tests/integration/test_settings.py`.
2. **Display save.** Met. `POST /settings` redirects 303 to `/settings?saved=display`. Invalid values return 400 with `Choose a currency` or `Choose a date format`. Only account columns change, and the unit tests check that amounts are untouched.
3. **Prefill and sticky flag.** Met. `update_display` ORs the stored flag, the submitted flag and "differs from the suggestion". The browser tests cover the prefill, the hand-set case and the stored flag.
4. **Change-password errors.** Met. The check order is current, then length, then match. Each message sits under its own field, nothing changes on error, and password values are not echoed.
5. **Change-password success.** Met. It redirects 303 to `/settings?saved=password`, keeps the current session, and `end_all` removes the others in one commit. A wrong current password adds no `LoginAttempt` row (unit test). AT-013 and AT-014 pass.
6. **Forgot page.** Met. The login page links to `/login/forgot`. The page is public and shows both commands. AT-015 passes.
7. **`reset-password`.**
   - Met: it uses `getpass.getpass` through the module, so the monkeypatch works.
   - Met: it checks for an account before prompting.
   - Met: errors go to stderr with exit 1.
   - Met: success clears login attempts and sessions in one commit, and `--username` prints first.
   - Met: nothing typed is printed.
   - AT-017 and AT-018 pass.
8. **CSRF and auth.** Met. Both POSTs return 403 without a token, and logged-out visitors are redirected. Covered in `test_settings.py`.
9. **Screen.** Met. I compared `factory/screens/settings.png` with the mockup at 1440 px. The card order, widths, About rows, fields and primary button match. These differences are intended:
   - The Display card is added per the design standard.
   - The Export button is disabled until T013.
   - The Review badge is absent in Milestone 1.
   - The demo data differs.
   The 390 px layout is covered by a browser test.
10. **`factory/validate all`.** Passes, reproduced.

Acceptance-test contract: the diff to `tests/acceptance/test_f01_login.py` only deletes five `skip` decorators. No assertions changed. `acceptance.toml` flips the matching five entries to `enabled`. AT-016 correctly stays pending for T006. The new tests use the shared fakes and the allowed `getpass` monkeypatch. No `.github/` changes.

## Correctness Pass Findings

1. **No attempt limit on change-password** (`services/auth.py:193`). Spec question, not a defect. The PRD lockout rule ("After 5 failed attempts within 15 minutes, further attempts are refused", F1 and the non-functional list) covers login attempts. The PRD change-password text only says wrong current password gives `Current password is incorrect` and nothing changes. The plan recorded the decision deliberately. The caller already holds a valid session, so the exposure is limited. I logged the resolution in the decision log. It is a possible hardening follow-up.
2. **`KeyboardInterrupt`/`EOFError` at getpass** (`cli.py`). Confirmed, Low. Ctrl-C at the prompt gives a traceback. The `finally` still disposes the engine and nothing is written. It is cosmetic.
3. **`new == current` accepted** (`services/auth.py`). Confirmed, Low. The PRD does not forbid it, and the result is harmless: it re-hashes and ends the other sessions.
4. **Hardcoded "12 characters" in the template.** Confirmed, Low. The PRD and the mockup both say 12, and the unit tests pin the message. It is only a duplication risk.
5. **Export button disabled while the text describes it as available.** Rejected as a defect. The plan and the task explicitly allow an inert button until T013, and it carries `aria-disabled`.

## Issues

No blocking issues.

Non-blocking:
- **Low, spec question:** no attempt limit on the Settings current-password check (finding 1). It is consistent with the PRD and the plan, so it is not a reason to send work back.
- **Low:** `reset-password` shows a raw traceback on Ctrl-C or EOF at the prompt. It is cosmetic with no data risk.
- **Low:** `change_password` accepts a new password equal to the current one. It is harmless and the PRD is silent.
- **Low:** the "12 characters" text is duplicated in the template instead of using `MIN_PASSWORD_LENGTH`. It would only matter if the constant changes.
- **Low:** in the 1440 px screenshot the sidebar background stops at about 900 px on this tall page. It comes from the existing frame, not this task, and is not a blocker.

## Test Coverage Review

Each criterion has tests that fail without the change:
- **Unit:**
  - `test_auth_service.py` covers wrong, short and mismatched passwords, success, session retention, no lockout row, and reset clearing attempts and sessions.
  - `test_settings_service.py` covers the summary and the flag rule table.
- **Integration:**
  - `test_settings.py` covers the page, Display save, errors, CSRF, auth gate, and the whitelist of `saved` values.
  - `test_cli.py` covers mismatch, short, success, `--username`, lockout cleared, no account, and passwords never printed.
  - `test_login.py` covers the link and the public forgot page.
- **Browser:** `test_settings_browser.py` covers the prefill, the phone layout and CSP console errors.
- **Acceptance:** AT-013, AT-014, AT-015, AT-017 and AT-018 are active and pass.

Gap: there is no test for Ctrl-C or EOF at the CLI prompts (finding 2).

## Follow-ups

Candidate task, optional (hardening and polish):
- Catch `KeyboardInterrupt`/`EOFError` in `reset-password` and exit cleanly.
- Use `MIN_PASSWORD_LENGTH` in the Settings hint text.
- Consider rejecting a new password equal to the current one.
- Consider a throttle on the Settings current-password check if the product wants one. That needs a PRD decision first.
