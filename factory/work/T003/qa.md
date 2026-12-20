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
7. **`reset-password`.** Met. It uses `getpass.getpass` through the module, checks for an account before prompting, sends errors to stderr with exit 1, clears login attempts and sessions in one commit, and `--username` prints first. Nothing typed is printed. AT-017 and AT-018 pass.
8. **CSRF and auth.** Met. Both POSTs return 403 without a token, and logged-out visitors are redirected. Covered in `test_settings.py`.
9. **Screen.** Met. I compared `factory/screens/settings.png` with the mockup at 1440 px. The card order, widths, About rows, fields and primary button match. Intended differences: the added Display card, the Export button disabled until T013, no Review badge in Milestone 1, and the demo data. The 390 px layout is covered by a browser test.
10. **`factory/validate all`.** Passes, reproduced.

Acceptance-test contract: the diff to `tests/acceptance/test_f01_login.py` only deletes five `skip` decorators. No assertions changed. `acceptance.toml` flips the matching five entries to `enabled`. AT-016 correctly stays pending for T006. The new tests use the shared fakes and the allowed `getpass` monkeypatch. No `.github/` changes.

## Correctness Pass Findings

1. **No attempt limit on change-password** (`services/auth.py:193`). Spec question, not a defect. The PRD lockout rule covers login attempts. The PRD change-password text only requires `Current password is incorrect` and no change. The plan recorded the decision deliberately, and the caller already holds a valid session. Resolution logged in the decision log. Possible hardening follow-up.
2. **`KeyboardInterrupt`/`EOFError` at getpass** (`cli.py`). Confirmed, Low. Ctrl-C gives a traceback. Nothing is written and the engine is still disposed.
3. **`new == current` accepted** (`services/auth.py`). Confirmed, Low. The PRD does not forbid it, and the result is harmless.
4. **Hardcoded "12 characters" in the template.** Confirmed, Low. It is only a duplication risk, since the PRD and mockup both say 12.
5. **Export button disabled while the text describes it as available.** Rejected as a defect. The plan and task explicitly allow an inert button until T013, and it carries `aria-disabled`.

## Issues

No blocking issues.

Non-blocking:
- **Low, spec question:** no attempt limit on the Settings current-password check. It is consistent with the PRD and the plan.
- **Low:** `reset-password` shows a raw traceback on Ctrl-C or EOF at the prompt. It is cosmetic with no data risk.
- **Low:** `change_password` accepts a new password equal to the current one. It is harmless and the PRD is silent.
- **Low:** the "12 characters" text is duplicated in the template instead of using `MIN_PASSWORD_LENGTH`.
- **Low:** the sidebar background stops at about 900 px in the tall 1440 px screenshot. It comes from the existing frame, not this task.

## Test Coverage Review

Each criterion has tests that fail without the change:
- **Unit:** `test_auth_service.py` and `test_settings_service.py` cover the service rules.
- **Integration:** `test_settings.py`, `test_cli.py` and `test_login.py` cover the routes, CLI and login page.
- **Browser:** `test_settings_browser.py` covers the prefill, the phone layout and CSP console errors.
- **Acceptance:** AT-013, AT-014, AT-015, AT-017 and AT-018 are active and pass.

Gap: there is no test for Ctrl-C or EOF at the CLI prompts.

## Follow-ups

Candidate task, optional (hardening and polish):
- Catch `KeyboardInterrupt`/`EOFError` in `reset-password` and exit cleanly.
- Use `MIN_PASSWORD_LENGTH` in the Settings hint text.
- Consider rejecting a new password equal to the current one.
- Consider a throttle on the Settings current-password check if the product wants one. That needs a PRD decision first.
