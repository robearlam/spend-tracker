# Build Record — T034: Budget and dismiss form hardening, request edge cases

Task: T034
Run: RUN-2026-12-21-T034-BUILD
Date: 2026-12-21

## Summary

All eleven defect fixes from the plan are in, each with tests. Two of the plan's fallbacks were
untested carry-forwards; both are now checked in a real browser.

- `hx-preserve` on the suggest form works inside the `outerHTML` swap of `#insights-content`: typed
  amounts survive an HTMX dismiss and undo. With `hx-preserve` removed, the browser test fails
  (the field falls back to the suggested "30"), so the test does catch it.
- Focus after a budget save by Enter is restored by htmx itself because the amount input now has an
  id. This holds for a good save and a refused one. No `app.js` handler was needed, so none was added.
- Budgets: the cell has `hx-sync="this:drop"`, an input id and the sanitised `next`. The bulk save
  refuses stale or forged ids with the form-level message. `suggest_budget_minor` is capped at
  `MAX_AMOUNT_MINOR`.
- Dismiss: a `suggest` hidden field on every dismiss form and the toast Undo keeps the form open
  (and `?suggest=1` on the non-HTMX redirect). `aria-expanded` spacing fixed. One browser test covers
  the dismiss swap, toast and Undo, with no console or page errors.
- Requests: an over-long login password is refused before any argon2 work and counts as an attempt.
  The 413 page is only sent if no response has started. `config._place` re-reads the key file.

Deviation from the plan to note: "Enter sends exactly one POST" does not fail on the base commit.
In Chromium one Enter fires `change` then `submit`, but the second request is queued on the element
the first swap replaces, so htmx never sends it. `hx-sync="this:drop"` is kept (it makes that explicit
and covers a slow response), and the browser test asserts both triggers fire and one request is sent,
but it cannot be shown to fail before the change. Every other test was checked or reasoned to fail
on the base (413 timing test run against the old condition: fails with a second `http.response.start`).

## Files Changed

Source
- `src/spend_tracker/domain/budgets.py`: cap the suggestion at `MAX_AMOUNT_MINOR`.
- `src/spend_tracker/config.py`: `_place` re-reads the existing key file; docstring updated.
- `src/spend_tracker/services/auth.py`: over-long password check in `login`, after the attempt is recorded.
- `src/spend_tracker/web/routes/auth.py`: catch `PasswordTooLongError`.
- `src/spend_tracker/web/middleware.py`: track `started`; replace with 413 only before the response starts.
- `src/spend_tracker/web/routes/budgets.py`: `next_url` into the cell; `_category_id`; stale-id form message.
- `src/spend_tracker/web/routes/insights.py`: `SuggestionForm.message`; `Links.month(suggest=)`; `suggest` field on dismiss and undo.
- Templates: `categories/_budget_cell.html`, `insights/_budgets.html`, `insights/_dismissed_toast.html`, `insights/_recommendation.html`, `insights/_recurring.html`, `macros/dismiss.html`, `dashboard/index.html`.

Tests
- `tests/unit/test_budgets_domain.py`, `test_budgets_service.py`, `test_auth_service.py`, `test_secret_key.py`
- `tests/integration/test_budgets_routes.py`, `test_insights_dismiss_routes.py`, `test_dashboard_routes.py`, `test_login.py`, `test_request_limits.py`
- `tests/integration/test_budgets_browser.py` (Enter once and focus; `next` survives the swap)
- `tests/integration/test_insights_browser.py` (new: dismiss swap, toast, Undo, suggest form kept)

Records: `factory/decisions.md` (two Build decisions), this file.

## Validation Evidence

Run from the project root, final pass after the lint and typecheck fixes:

- `factory/validate lint`: PASS (ruff check, ruff format, import-linter 4 kept 0 broken, bandit, repo hygiene clean).
- `factory/validate typecheck`: PASS (mypy strict, 237 source files).
- `factory/validate build`: PASS.
- `factory/validate test`: PASS, 2273 passed, 3 skipped (Docker tests need `SPEND_TRACKER_DOCKER_TESTS=1`), 142.97s. Includes the browser tests, AT-068, AT-069 and AT-071 unedited.
- `factory/validate screens`: PASS, 19 passed.
- `factory/validate all`: PASS (5/5).

Earlier in the pass `factory/validate all` failed on one line too long in a test, a mypy name clash
in `routes/budgets.py` and a format diff; all fixed, no validate-fix round beyond the first.

Spot checks of the carry-forwards (temporary edits, restored): without `hx-preserve` the suggest-form
browser test fails; the 413 timing test fails with the old condition.

## Acceptance Tests Enabled

None: the task lists no PRD acceptance tests. AT-068, AT-069 and AT-071 pass unedited. No change to
`factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Assumption: a bad id with an amount is refused through the service by adding a sentinel id (-1), so
  real rows are still validated and nothing is saved. A cleaner contract (a service-level validate call)
  could replace this later.
- Assumption: the over-long login message is the shared `PasswordTooLongError` text, shown on the login form.
- Follow-up: the "Enter once" defect did not reproduce in Chromium (see Summary); worth confirming
  against Firefox or Safari if those matter.
- Follow-up: group dismissal of an audit and its call-outs is unchanged, as the plan says.
- Temporary probe file `tests/integration/test_tmp_probe.py` was added and removed with `git rm`; it is not in the commit.
- No CI workflow change, no new dependency, no inline script or `style=`, no log line gained user data.

## Standards Additions

- `data-testid="suggest-form-error"`: the form-level message on the Suggest budgets form.
- `suggest` hidden field on the dismiss and undo forms (carries `suggest=1` to keep the suggest form open).
- Pattern: an HTMX form triggered on both `change` and `submit` uses `hx-sync="this:drop"` and gives its input an id, so one Enter sends one request and focus is restored after the swap.
- `hx-preserve` with a stable id (`suggest-form`) keeps typed values across a swap of an ancestor.
