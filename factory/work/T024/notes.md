# T024 notes

- Correctness pass: 3 findings (all nits). QA confirmed 2 (suggest form lost on HTMX dismiss/undo; missing space before `aria-expanded` in dashboard/index.html), rejected 1 (risers skip set), all non-blocking.
- Plan decision accepted: audit and per-category call-outs get no "Not relevant" button; fees key stays `fees`.
- Build commit 0c0c51e verified; QA re-ran `factory/validate all`, 5/5 passed.

## Follow-ups
- Keep the suggested-budgets form across dismiss/undo; fix the attribute spacing in dashboard/index.html; add the browser test for the HTMX swap, toast and CSP console errors; decide whether audit and call-outs should be dismissible as a group.
