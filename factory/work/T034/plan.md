# Task Plan — T034: Budget and dismiss form hardening, request edge cases

Task: T034
Run: RUN-2026-12-21-T034-PLAN
Date: 2026-12-21

## Goal

The budget and dismiss forms behave well with the keyboard and with stale pages. The HTMX dismiss swap is covered by a real-browser test. The request-limit edge cases left over from T025 (login password length, 413 after a response has started, key-file race) are closed. No new feature or page; every item is a defect fix with a test that fails before and passes after.

## Acceptance Criteria

Budgets (T023 follow-ups)
1. Pressing Enter in a changed budget field on Categories & Rules sends exactly one `POST /budgets/{id}` (today `change` and `submit` both fire).
2. After a save by Enter (success or refused value) focus is still in that budget field.
3. A saved budget cell returned to HTMX keeps the form's `next` value: a page at `/categories?q=x&source=starter&page=2` still holds that `next` after the swap, and a later no-JS Enter-submit redirects back to it. A hostile `next` is still reduced to `/categories` by `safe_next`.
4. In the Suggest budgets bulk save, a category id that no longer exists (stale page) or is not a plain number (forged) never vanishes silently: the save is refused (400, nothing saved), the form comes back with every typed value, and a form-level message reads `Some categories in this form no longer exist. Check the amounts and save again.` Row-level errors for real rows still show under their field. A blank amount on a bad id is still skipped. A 5,000-digit id does not cause a 500.
5. `suggest_budget_minor` never returns more than `MAX_AMOUNT_MINOR`, so a suggested value always passes `parse_budget_minor`.

Dismiss (T024 follow-ups)
6. Dismissing or undoing from Insights while the Suggest budgets form is open leaves it open (`suggest=1` carried by every dismiss/undo form; the non-HTMX redirect keeps `?suggest=1`). Amounts typed in it survive an HTMX dismiss or undo.
7. `dashboard/index.html` has a space before `aria-expanded` on the "Show top N" button (line 118).
8. One `@pytest.mark.browser` test: click "Not relevant", the entry leaves the list via the HTMX swap (no page reload), the toast appears, Undo restores it, and there are no console or page errors (CSP). Audit and call-out group dismissal behaviour is unchanged.

Requests (T025 follow-ups)
9. `auth.login` rejects a password longer than `MAX_PASSWORD_LENGTH` before any argon2 work (including the dummy hash). The login page shows `Password must be at most 128 characters` with status 400. The attempt counts as a failed attempt.
10. `CsrfMiddleware` sends the 413 "Too large" page only if no response has started; if one has, the middleware forwards it and sends nothing more.
11. `config._place` re-reads the key file immediately before `os.replace`: a key written by another process after `load_secret_key`'s first read wins and is not overwritten; a blank file is still replaced.

General
12. AT-068, AT-069 and AT-071 pass unedited. No inline script or `style=` attribute is added. No log line gains a description, amount, username or password. `factory/validate all` passes.

PRD acceptance tests turned on: none (task lists none); AT-068, AT-069, AT-071 must stay green.

## Design

UI (no visual change; behaviour and markup attributes only)
- `categories/_budget_cell.html`: form gets `hx-sync="this:drop"` (the second trigger of one Enter press is dropped, so one request); the amount input gets `id="{{ budget_dom_id }}-amount"` (htmx restores focus and caret after an `outerHTML` swap only for elements with an id); the hidden `next` input uses `budget_next` (the cell context value), falling back to `/categories`.
- `insights/_budgets.html` suggest form: `id="suggest-form"` with `hx-preserve` so the typed amounts persist across the swap of `#insights-content`; new form-level message above the list, `<p role="alert" data-testid="suggest-form-error">` in danger colour tokens (same style as other form error hints; reuse `hint_line` or the error text class from `macros/field.html`), shown when `suggestion_form.message` is set.
- `macros/dismiss.html`: `dismiss_form(token, kind, key, month, class="", suggest=false)` adds `<input type="hidden" name="suggest" value="1">` when `suggest`. Call sites in `_recommendation.html` and `_recurring.html` pass `report.suggestions is not none`. `_dismissed_toast.html` Undo form does the same.
- `dashboard/index.html` line 118: `data-less="..." aria-expanded`.

HTTP routes
- `POST /budgets/{category_id}`: reads `next` already; passes `safe_next(next_url)` into `_cell(..., next_url=...)` as `budget_next` for both the success and the 400 cell.
- `POST /budgets`: parses ids with a helper `_category_id(text) -> int | None` (ASCII digits only, at most 18 digits); unparseable ids with a non-blank amount set the form-level message and are left out of `entries`; unknown-id errors from the service (message equals `CategoryNotFoundError().message`) set it too. `SuggestionForm` gains `message: str = ""`.
- `POST /insights/dismiss` and `/insights/dismiss/undo`: new optional `suggest: Annotated[str | None, Form()] = None`. `_render_fragments(..., suggest=suggest == "1")` passes it to `_context`; the redirect URL for no-JS posts uses `Links.month(month, suggest=True)`. `Links.month` gets an optional `suggest: bool = False`.
- `POST /login`: catches `PasswordTooLongError` alongside the existing errors.

Data model, CLI: none.

Standards Additions (for the design standard, per the task note): `data-testid="suggest-form-error"`; the `suggest` hidden field on the dismiss and undo forms; `hx-sync="this:drop"` plus an input `id` on the budget cell as the pattern for HTMX forms that trigger on both `change` and `submit`.

## Approach

Each item is a small local fix; no new modules or dependencies, layers unchanged.

- Double submit: htmx default is to queue a second request on the same element, so `change` then `submit` from one Enter yields two POSTs. `hx-sync="this:drop"` drops the second while the first is in flight; the first response replaces the form.
- Focus: add the input id (htmx 2 restores focus on id'd elements across a swap). Verify in the browser test; if htmx does not restore it for this swap, add a small `htmx:afterSettle` handler in `static/js/app.js` that refocuses `[data-testid=budget-input]` inside the swapped form when the event came from a submit (no inline script, file already CSP-clean).
- `next`: the cell template previously used `current_url`, which only the full page supplies, so HTMX answers fell back to `/categories`. Pass the sanitised posted value instead.
- Bulk save: keep the service contract (`InvalidBudgetsError` with per-id errors, one commit, nothing saved on error). The route turns bad ids into a form message; the service already reports unknown ids. Unparseable ids are never sent to the service (avoids `int()` on huge digit strings).
- Suggestion cap: in `domain/budgets.suggest_budget_minor` return `min(steps * BUDGET_ROUND_MINOR, MAX_AMOUNT_MINOR)`.
- Dismiss keeps the form: carry `suggest` through the dismiss forms; `hx-preserve` on the form keeps typed values (htmx moves the preserved element into the new content). If `hx-preserve` proves unreliable inside an `outerHTML` swap of an ancestor, fall back to server-side: route test still holds, browser test asserts only that the form stays open, and the decision is recorded.
- Login: in `services/auth.login`, after the lockout check records the attempt and before the account lookup, `if len(password) > MAX_PASSWORD_LENGTH: logger.warning("Failed login attempt"); raise PasswordTooLongError`. Recording the attempt first keeps over-long passwords from being a free way to probe lockout state. The route catches `PasswordTooLongError` and renders the existing login error.
- 413: in `CsrfMiddleware.send_with_cookie`, track `started` (set when an `http.response.start` passes through). When `guard.exceeded` and not started, send the 413 page once and swallow the rest; when started, forward messages unchanged.
- Key file: in `config._place`, the `path.exists()` branch first calls `_read_key(path)` and returns a non-blank winner; only a blank or missing file is replaced. Update its docstring.

Files: `src/spend_tracker/web/routes/budgets.py`, `web/routes/insights.py`, `web/routes/auth.py`, `web/middleware.py`, `services/auth.py`, `domain/budgets.py`, `config.py`, templates `categories/_budget_cell.html`, `insights/_budgets.html`, `insights/_recommendation.html`, `insights/_recurring.html`, `insights/_dismissed_toast.html`, `macros/dismiss.html`, `dashboard/index.html`, possibly `static/js/app.js`.

## Slices

1. Domain: cap `suggest_budget_minor`; unit tests.
2. Config: `_place` re-read; unit tests.
3. Login: over-long password check in `auth.login` and route catch; unit and integration tests.
4. Middleware: 413 only before the response starts; integration test.
5. Budget cell: `hx-sync`, input id, `budget_next` through `_cell`; integration tests, then browser tests (Enter once, focus, next survives).
6. Bulk save: `_category_id`, `SuggestionForm.message`, template message; integration tests.
7. Dismiss: `suggest` field in macro, toast and routes, `Links.month(suggest=)`, `hx-preserve` on the form, attribute spacing fix; integration tests.
8. Browser test of the dismiss swap, toast, Undo, preserved suggest form, no console errors.
9. Standards Additions note; run `factory/validate all`.

## Test Plan

Each test must fail on the base commit.

| Criterion | Test |
|---|---|
| 1 Enter once | Browser, `tests/integration/test_budgets_browser.py`: count requests matching `**/budgets/*` via `page.on("request")`; change the value, press Enter, wait for the response; assert exactly 1. |
| 2 Focus kept | Same browser test: `expect(field).to_be_focused()` after a good Enter-save and after a refused (`abc`) one. |
| 3 `next` survives | Integration, `tests/integration/test_budgets_routes.py`: HTMX POST with `next=/categories?q=x&page=2` returns a cell whose hidden `next` equals it, for success and 400; a hostile `next=https://x.test/` yields `/categories`. |
| 4 Stale or forged id | Integration, same file: POST `/budgets` with a deleted id, with `category_id=abc` and an amount, and with a 5,000-digit id: 400, form message `Some categories in this form no longer exist...` shown, typed values for real rows kept, nothing saved (budget rows unchanged); blank amount on a bad id: redirect, no message. Unit, `tests/unit/test_budgets_service.py`: unknown id still yields `InvalidBudgetsError` and saves nothing. |
| 5 Cap | Unit, `tests/unit/test_budgets_domain.py`: a huge total returns `MAX_AMOUNT_MINOR` and `parse_budget_minor(amount_text(value))` accepts it; service test `suggest_budgets` over a very large spend. |
| 6 Form kept | Integration, `test_insights_dismiss_routes.py`: HTMX dismiss and undo with `suggest=1` return a body containing `suggest-form` and `data-testid="suggest-form"` and the `suggest` hidden field on dismiss forms and the toast Undo; without it the form is absent; non-HTMX dismiss redirects to `...&suggest=1`. Browser test (criterion 8) types a value in the form, dismisses, asserts the form is open with the value. |
| 7 Spacing | Integration, `test_dashboard_routes.py`: rendered page contains `data-less="Show top N" aria-expanded` (assert via parsed HTML that the button has both attributes and the raw text has no `"aria-expanded` directly after a closing quote). |
| 8 Browser dismiss | New `tests/integration/test_insights_browser.py` (`@pytest.mark.browser`, `live_server` and `page` fixtures, sandbox convention from the testing standard, seeding as in `test_budgets_browser.py`): marker on `document.body` survives; row gone; `toast` visible with the entry name; Undo restores the row; console and page error list empty. Locate by role, text and `data-testid`. |
| 9 Long password | Unit, `tests/unit/test_auth_service.py` (or the existing login unit module): 129-char password raises `PasswordTooLongError`, `_password_matches` is never called (monkeypatched to fail), one `LoginAttempt` is recorded. Integration, `test_login.py`: 400 and the exact message on the page, a 128-char wrong password still gets the normal credentials message. |
| 10 413 timing | Integration, `test_request_limits.py`: a test-only route added to an app from `app_factory` that starts a streaming 200 response and then reads the oversized body; the client sees one 200 response, no second start (assert on the ASGI messages through a small raw-ASGI wrapper), and existing 413 tests stay green. |
| 11 Key race | Unit, `test_secret_key.py`: call `_place` with an existing non-blank key file: returns that key, the file is unchanged, temp is not consumed; a blank file is replaced. Plus a `load_secret_key` test where `_read_key` is patched to return blank on the first call and the file then holds a key (a second process won): the winner's key is returned and kept. Optionally two threads with a `Barrier` calling `load_secret_key`: both return the same key. |
| 12 General | AT-068, AT-069, AT-071 run unedited in `factory/validate test`; the browser tests assert no console errors; `factory/validate lint`, `typecheck`, `all`. Log assertions via `caplog` in the login test: no username or password in records. |

## Risks

- `hx-preserve` inside an `outerHTML` swap of its ancestor may misbehave (stale `current` text, lost focus). Mitigation: the browser test covers it; fallback is to let typed values reset and keep only the form open.
- `hx-sync="this:drop"` drops a genuine second edit made while the first save is in flight. Acceptable: the field keeps its value and the next change saves it.
- htmx focus restoration after swap depends on the htmx version vendored; the `app.js` fallback is planned.
- The 413 test needs a test-only route; keep it local to the test and not part of `create_app`.
- Browser tests in the sandbox need the single-process Chromium convention.

## Decisions

- Over-long login password counts as a failed attempt and raises the same `PasswordTooLongError` message as the setup and settings forms — the task asks for the same message, and recording the attempt keeps lockout accounting uniform.
- The stale or forged id case is a form-level message plus a 400 with nothing saved — consistent with the existing all-or-nothing bulk save and needs no new row UI.
- Non-numeric and over-long ids are dropped in the route (only when the amount is non-blank) rather than sent to the service — keeps `int()` off untrusted digit strings and the service signature unchanged.
- Suggested budgets are capped at `MAX_AMOUNT_MINOR` in the domain function — the single place the suggestion is computed, so every caller is covered.
- `hx-sync="this:drop"` for the double submit, rather than removing `submit` from the trigger — keeps the no-JS and Enter paths working and changes one attribute.
- The `suggest` flag travels as a hidden form field, and `hx-preserve` keeps typed amounts — smallest change that keeps the form open across dismiss and undo without new routes.
- Group dismissal of an audit and its call-outs is left as it is — the task says the PRD wording does not decide it.
