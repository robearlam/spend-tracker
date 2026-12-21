# QA Review — T034: Budget and dismiss form hardening, request edge cases

Task: T034
Run: RUN-2026-12-21-T034-QA
Base commit: b9edfbc71663a4cbc4990f8a6431a8f551caf3f1

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck, build, test (2273 passed, 3 Docker skips) and screens (19 passed) all pass. No blocking issues. No workflow files changed. No mockup is named by the task, so the screens check was limited to confirming that screens still render. No earlier acceptance test file was touched.

## Acceptance Criteria Review

1. Enter sends one POST: met. `hx-sync="this:drop"` is on the cell form. The browser test asserts both `change` and `submit` fire and one POST is sent. Build admits the test can't be shown to fail on base (see Test Coverage Review).
2. Focus kept after Enter-save, good and refused: met. The input has `id="budget-N-amount"`, and the browser test asserts `to_be_focused` after both saves.
3. `next` kept on the HTMX cell: met. `save_budget` passes `safe_next(next_url)` as `budget_next` for both the success and the 400 cell. Integration tests cover `/categories?q=x&source=starter&page=2`, a later plain submit redirecting back to it, and hostile values (`https://x.test/`, `//x.test/...`, empty) reduced to `/categories`.
4. Stale or forged id in bulk save: met. `_category_id` accepts ASCII digits only, at most 18 of them, so a 5,000-digit id never reaches `int()`. A bad id with a non-blank amount makes the save refuse through the service, with nothing saved and a 400. Unknown-id errors are replaced by the form-level message `Some categories in this form no longer exist. Check the amounts and save again.` Row errors for real rows still show. Typed values are kept. A blank amount on a bad id is skipped (303). Tests cover `999999`, `abc`, `-1`, `1.5`, empty, Arabic-Indic digits, 5,000 digits and 19 digits.
5. Suggestion cap: met. `min(steps * BUDGET_ROUND_MINOR, MAX_AMOUNT_MINOR)`, with a unit test.
6. Suggest form stays open across dismiss and undo: met. The `suggest` hidden field is on the dismiss macro (both call sites) and the toast Undo. Both routes accept `suggest`. The non-HTMX redirect keeps `?suggest=1`. `hx-preserve` with `id="suggest-form"` keeps typed amounts. The browser test fails with `hx-preserve` removed, per Build.
7. `aria-expanded` spacing: met, at `dashboard/index.html` line 118, with a test.
8. Browser test of the dismiss swap: met. `tests/integration/test_insights_browser.py` covers the swap without a reload, the toast, Undo, and no console or page errors. Group dismissal is unchanged.
9. Over-long login password: met. `auth.login` checks the length after the attempt is recorded and before any argon2 work, including the dummy hash. It raises `PasswordTooLongError`, which the route renders as a 400. Unit and integration tests cover it.
10. 413 only before a response starts: met. `started` is tracked in `send_with_cookie`. The timing test fails with the old condition, per Build.
11. Key file re-read in `_place`: met. A non-blank winner is returned, and a blank file is replaced.
12. General: met. AT-068, AT-069 and AT-071 pass unedited. The diff adds no inline script, no `style=` attribute and no log line carrying user data. The only new log line is the constant `Failed login attempt`.

## Correctness Pass Findings

1. `_budget_cell.html` `hx-sync="this:drop"` drops a second change made while the first save is in flight. Confirmed as an edge case, non-blocking. Dropping is the plan's accepted risk. Once the first response swaps in, the field shows the server value again, so the user sees that the edit did not stick. It is not silent. Using `this:replace` would abort the first request and send two POSTs for one Enter, which breaks criterion 1. Treated as a spec question, and the resolution is added to the decision log.
2. `_dismissed_toast.html` `report.suggestions is not none` with an Undefined `report`. Rejected. `_render_fragments` always builds `report` from `insights_for_month`, which returns an `InsightsReport`, and the toast context is `{**context, ...}`. `report` is always defined.
3. `hx-preserve` on the suggest form keeps stale error state after a dismiss or undo. Confirmed as a minor edge case, non-blocking. A 400 error state (`suggest-form-error`, row hints) persists until the next full page load or save. The data is still correct, and the form content depends only on budgets and spend, not on dismissals. This is the cost of the chosen design (plan decision on `hx-preserve`).
4. The `auth.login` docstring omits `PasswordTooLongError`. Confirmed, Low. The docstring at `src/spend_tracker/services/auth.py` lines 71-72 lists only `LockedOutError` and `InvalidCredentialsError`. The distinct message is what criterion 9 asks for. The only caller is the web route, which catches it.

## Issues

All non-blocking:

- Low: the `login` docstring omits the new `PasswordTooLongError` (`src/spend_tracker/services/auth.py:71`). It doesn't block because the behaviour matches the criterion and the route handles it.
- Low: a stale error state in the preserved suggest form after dismiss or undo (`src/spend_tracker/web/templates/insights/_budgets.html:20`). It doesn't block because the data stays correct and the state clears on the next load or save.
- Low: a second budget edit made during an in-flight save is dropped, and the field reverts to the server value (`src/spend_tracker/web/templates/categories/_budget_cell.html:10`). It doesn't block because the plan accepts it and the revert is visible.
- Medium: the bulk-save refusal uses a sentinel id (`-1`, amount `"1"`) to push the service into refusing (`src/spend_tracker/web/routes/budgets.py`, `_NO_SUCH_ID`). It works, and the tests cover it. It doesn't block because behaviour is correct. A service-level validate call would be cleaner (Build notes the same).
- Spec question, non-blocking: the "Enter sends exactly one POST" defect did not reproduce in Chromium, so the fix is defensive and its test can't fail on base. Recorded in the decision log under finding 1.

## Test Coverage Review

- Criteria 3, 4, 5, 6, 7, 9, 10 and 11 each have a test that fails without the change (route, unit and integration tests, plus the 413 and `hx-preserve` spot checks Build reports).
- Criteria 1 and 2: the Enter-once browser test passes on base as well as on HEAD, as Build admits. It documents the behaviour and guards focus restoration, but it gives no regression protection for `hx-sync`. The route test only asserts the attribute is present.
- Criterion 8 has a real-browser test.
- No new acceptance test defines its own subclass or stand-in of an internal interface. The 413 test adds a local test-only route to an app from `app_factory`, not a stand-in for a port.
- Checks I couldn't run: none. I didn't re-run the spot checks of temporarily reverting the source. I took those from the build record.

## Follow-ups

Candidate task: tidy-up of T034 leftovers.

- Add `PasswordTooLongError` to the `auth.login` docstring.
- Replace the `-1` sentinel in the bulk save with a service-level id validation call.
- Reset the preserved suggest form's error state on dismiss or undo, for example by dropping `hx-preserve` and re-posting typed values, or by clearing the message client-side.
