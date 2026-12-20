# T005 orchestrator notes

- Plan advanced; Build committed as 70634c1, validate all 5/5 (574 passed, 68 skipped). Verified commit exists.
- Correctness pass (medium): 6 findings (1 important, 5 nit). All passed to QA as carry-forwards to confirm or reject.
  1. middleware.py:128 CSRF buffers up to ~241 MB before auth/CSRF check (important).
  2. services/imports.py:664 purge DELETE uncommitted on error path (nit).
  3. services/imports.py:600 one non-PDF aborts whole batch (nit).
  4. domain/merchant.py:341 trailing-state rule drops a name word (nit).
  5. web/static/js/app.js:1291 drop handler no dedupe / window-level preventDefault (nit).
  6. web/routes/imports.py:1097 preview id in URL path (nit).
- QA outcome: Pass With Minor Issues. Findings 1, 3, 4, 5 confirmed non-blocking; 2 and 6 rejected. Validate all re-run by QA: 5/5.

## Follow-ups
- Tighten request-body limits (small cap for /login, /setup; large cap only for authenticated POST /import, check auth/CSRF before buffering) and polish uploads (drop dedupe/24 cap, window-level drag preventDefault, merchant trailing-state heuristic).
