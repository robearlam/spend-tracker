# T025 notes

- Plan advanced; Build committed 337307e; I re-ran `factory/validate all`: 5/5 pass (2056 passed, 12 skipped).
- Correctness pass (medium): 6 findings, passed to QA as carry-forwards (2 flagged important: config.py:77 key overwrite race in `_place`; services/auth.py:165 multi-process set-up race with different usernames; 4 nits: middleware.py:182 64KB cap pre-auth, :223 ASGI double response.start, auth.py:111 login has no password length cap, middleware.py:63 no-store overwrites route headers). QA decision: Pass With Minor Issues. Findings 1, 2, 4, 5, 6 confirmed non-blocking; 3 rejected (criteria require the cap).
- Unverified: QA unsure whether the Chromium browser test (emoji code-point check, criterion 8) actually ran.

## Follow-ups
- Re-read key file inside `config._place` before replace (two-process cold start); reject over-long passwords in `login` before hashing; only replace the response with 413 if no `http.response.start` has been sent; consider DB-level single-account guarantee for multi-process deployments.
