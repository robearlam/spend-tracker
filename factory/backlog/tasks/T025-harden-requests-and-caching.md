# T025 — Harden request limits, account set-up and caching
Epic: E8
Milestone: M2
Depends on: T005, T013
Size: M
Priority: 210
Acceptance tests: None

## Summary

Small unauthenticated and form requests cannot make the server buffer a statement-sized body, two concurrent first-run set-ups cannot produce a 500, and pages that show transactions are not cached. This clears the M1 security follow-ups from T001, T002, T005, T010 and T013.

## Scope

In scope:
- **Body limits:** a small cap (for example 64 KB, a constant in `domain/thresholds.py`) for `/login`, `/setup` and every other form post; the large `MAX_UPLOAD_BODY_BYTES` cap applies only to an authenticated `POST /import`, and login and CSRF are checked before the body is buffered. Over the cap answers 413 without reading the rest.
- **Set-up robustness:** the secret key is written atomically (temp file and rename) and an empty key file is regenerated; a concurrent second `POST /setup` that loses the race answers 404 (like any later visit), not 500; `MAX_PASSWORD_LENGTH` in `domain/thresholds.py` with the PRD-style message; the set-up and Settings templates pass the minimum length to the JS and the script counts code points, not UTF-16 units; Settings uses `MIN_PASSWORD_LENGTH` instead of a literal 12.
- **Sessions:** expired `user_session` rows are pruned at login (or startup); a `POST /login` made while already logged in redirects to the dashboard instead of a 403.
- **Caching:** `Cache-Control: no-store` and `Vary: Cookie` on authenticated HTML responses and on the CSV export (T013 follow-up).
- **Tests:** an HTTP-level export test with more than 500 rows (T013 follow-up).

Out of scope: widening the CSV formula-escape set to a leading tab or CR (needs an ADR-004 amendment first; raised in the M1 retrospective); a database-level lockout guard; rate-limiting the change-password form.

## Acceptance Criteria

- [ ] Integration tests: a 1 MB body to `/login` and `/setup` is refused 413; a statement-sized upload from a logged-out client is refused before buffering (no body read); the authenticated import of the largest allowed upload still works; two threads posting `/setup` yield one 303 and one 404.
- [ ] Unit tests for the atomic secret write (empty file, partial file, existing key kept) and for the code-point password count in a browser test.
- [ ] Response-header tests for `no-store` and `Vary` on a page and on the export, and none on `/healthz` or static files.
- [ ] M1 acceptance tests AT-001 to AT-018 and AT-050 still pass.
- [ ] `factory/validate all` passes.

## Notes

- Record the chosen caps in `factory/adr/ADR-006-security.md` as a dated addendum in the same change (the task may edit that ADR; do not rewrite earlier text).
