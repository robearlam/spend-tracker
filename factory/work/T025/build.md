# Build Record — T025: Harden request limits, account set-up and caching

Task: T025
Run: RUN-2026-12-21-T025-BUILD
Date: 2026-12-21

## Summary

All nine slices of the plan are built.

- **Body caps.** `MAX_FORM_BODY_BYTES` (64 KB) applies to every POST/PUT/PATCH/DELETE. The large cap applies only to `POST /import` from a logged-in session. A declared `Content-Length` over the cap gets 413 before any body is read. A chunked body is cut off as it streams, both while the middleware buffers a form for its token and while a route reads a body whose token came in the `X-CSRF-Token` header.
- **Password length.** `MAX_PASSWORD_LENGTH` (128) and `PasswordTooLongError` are enforced through `validate_new_password` for create account, change password and `reset-password`. The over-long message shows under the field on set-up and Settings.
- **Templates and JS.** The set-up and Settings templates take the minimum from the `min_password_length` template global and a `data-min-length` attribute. `app.js` reads that attribute and counts code points.
- **Concurrent set-up.** `create_account` checks, inserts and commits under a lock. An `IntegrityError` becomes `AccountExistsError`, so the route answers 404.
- **Secret key.** `load_secret_key` writes a 0600 temp file, syncs it, then links it into place (missing file) or replaces it (blank file). An existing key is never touched. The temp file is always removed.
- **Sessions.** `sessions.prune_expired` runs at login. A `POST /login` made while logged in, with a valid pre-login token, answers 303 to `/dashboard` and records nothing.
- **Caching.** Every response except `/healthz` and `/static` carries `Cache-Control: no-store` and `Vary: Cookie`.
- **Docs.** The ADR-006 addendum is added.
- **Planner's risk, resolved.** Raising from the limited `receive` did not surface as `BodyTooLargeError`. FastAPI turns any other body-parse exception into a 400, and `BaseHTTPMiddleware` wraps errors in an `ExceptionGroup`. Making the error an `HTTPException` (the plan's fallback) did not help either, because the group still hid it. Final design: the limited `receive` (`_BodyGuard`) records that the cap was passed, and the CSRF middleware's `send` wrapper replaces whatever response the route produced with the 413 page. A test proves this for a chunked header-token POST. See the decision logged for T025.

## Files Changed

Source
- `src/spend_tracker/domain/thresholds.py`: `MAX_FORM_BODY_BYTES`, `MAX_PASSWORD_LENGTH`.
- `src/spend_tracker/domain/errors.py`: `PasswordTooLongError`.
- `src/spend_tracker/web/middleware.py`: body limits (`_body_limit`, `_read_body(limit)`, `_BodyGuard`), the 413 replacement, the stale-login token exception, and the cache headers (`add_vary_cookie`).
- `src/spend_tracker/web/routes/auth.py`: logged-in `POST /login` redirects.
- `src/spend_tracker/web/routes/settings.py`: shows `PasswordTooLongError` under the new-password field.
- `src/spend_tracker/web/templating.py`: `min_password_length` global.
- `src/spend_tracker/web/templates/auth/setup.html`, `src/spend_tracker/web/templates/settings/index.html`: minimum length from the global, plus `data-min-length`.
- `src/spend_tracker/web/static/js/app.js`: reads `data-min-length`, counts code points.
- `src/spend_tracker/services/auth.py`: length check, set-up lock and `IntegrityError` handling, prune at login.
- `src/spend_tracker/services/sessions.py`: `prune_expired`.
- `src/spend_tracker/config.py`: atomic secret key write.
- `factory/adr/ADR-006-security.md`: addendum.

Tests
- New: `tests/integration/test_request_limits.py`, `tests/integration/test_cache_headers.py`.
- Extended: `tests/integration/test_setup.py`, `test_settings.py`, `test_login.py`, `test_cli.py`, `test_export_routes.py`, `test_setup_browser.py`, `tests/unit/test_auth_service.py`, `test_sessions_service.py`, `test_secret_key.py`.

`src/spend_tracker/app.py` is unchanged: the final design needs no exception handler.

## Validation Evidence

| Command | Result | Counts |
|---|---|---|
| `uv run pytest tests/unit tests/integration -m "not browser"` (before the new tests, on the first middleware change) | pass | 1877 passed, 50 deselected |
| `factory/validate all`, round 1 | FAIL | lint: two E501 in the new test; typecheck: two errors; test: 1 failed (event-loop clash in the hand-built ASGI test) |
| `factory/validate all`, round 2 | FAIL | typecheck: one `no-any-return` in `test_setup.py` |
| `factory/validate all`, round 3 (final) | PASS (5/5) | see below |

Final `factory/validate all`:

- `factory/validate lint`: PASS. ruff check, ruff format, lint-imports (4 contracts kept), bandit, repo hygiene clean.
- `factory/validate typecheck`: PASS. mypy strict, no issues in 224 source files.
- `factory/validate build`: PASS.
- `factory/validate test`: PASS. 2056 passed, 12 skipped. The skips are the Docker tests and the pending F10 acceptance tests, all unchanged.
- `factory/validate screens`: PASS. 19 passed.

This is 3 validate rounds, with the last one green.

Acceptance criteria mapped to tests:

| Criterion | Test |
|---|---|
| 1-4 | `test_request_limits.py` (1 MB to `/login` and `/setup`, logged-out import with a `receive` that raises, header-token declared length, chunked with the token in the form, chunked with the token in the header, 24 files accepted when logged in, same upload logged out refused). The existing 413 tests in `test_import_routes.py` still pass. |
| 5 | `test_secret_key.py` |
| 6 | `test_setup.py` (two threads on a barrier, plus the lost-race 404) |
| 7 | `test_auth_service.py`, `test_setup.py`, `test_settings.py`, `test_cli.py` |
| 8 | `test_setup.py`, `test_settings.py`, `test_setup_browser.py` (12 emoji count as 12) |
| 9 | `test_sessions_service.py`, `test_auth_service.py`, `test_login.py` |
| 10 | `test_login.py` (stale form redirects, no session or attempt; forged token still 403) |
| 11 | `test_cache_headers.py` |
| 12 | `test_export_routes.py` (520 rows, header once, no duplicates, date order) |
| 13 | ADR-006 addendum; `factory/validate all` green |

## Acceptance Tests Enabled

None. T025 has no PRD acceptance tests (task file: "Acceptance tests: None"). `factory/backlog/acceptance.toml` is unchanged. AT-001 to AT-018 and AT-050 pass unchanged, and no acceptance assertion was edited.

## Assumptions and Follow-ups

- A request that exceeds the cap while the route reads the body is detected by the middleware replacing the response. If a route ever streams its response before reading the body, the replacement could not apply. No current route does this.
- The "lost race" test patches `auth.account_exists` through `monkeypatch`, as the plan's Test Plan specifies. This is an integration test, not an acceptance test.
- Bytes are counted from the ASGI body messages. A multipart import's token still sits in the body, so only an authenticated user can make the server buffer up to the large cap (stated in the ADR addendum).
- No CI workflow changes.

## Standards Additions

- Template global `min_password_length` (from `MIN_PASSWORD_LENGTH`) and the `data-min-length` attribute on password inputs, read by `app.js`.
- Thresholds `MAX_FORM_BODY_BYTES` and `MAX_PASSWORD_LENGTH`; error `PasswordTooLongError`.
- Rule: every non-static, non-health response carries `Cache-Control: no-store` and `Vary: Cookie`.
