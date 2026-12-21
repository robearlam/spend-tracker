# T034 — Budget and dismiss form hardening, request edge cases
Epic: E10
Milestone: M3
Depends on: T024, T025
Size: M
Priority: 360
Acceptance tests: None

## Summary

The budget and dismiss forms behave well with the keyboard and with stale pages, the HTMX swap path is covered by a real browser test, and the remaining request-limit edge cases from T025 are closed.

## Scope

In scope:
- **Budgets (T023 follow-ups):** pressing Enter in a budget field submits once; focus stays in the field after a save; the `next` value survives HTMX cell responses; a stale or forged category id in the bulk save shows an error instead of vanishing; suggested budgets are capped at `MAX_AMOUNT_MINOR`.
- **Dismiss (T024 follow-ups):** the suggested-budgets form is kept across dismiss and undo; fix the attribute spacing in `dashboard/index.html`; add one `@pytest.mark.browser` test of the dismiss swap, the toast and no CSP console errors. Whether an audit and its call-outs may be dismissed as a group is not decided here (PRD wording); leave behaviour as it is.
- **Requests (T025 follow-ups):** reject an over-long password in `login` before hashing (same message as the form check); send a 413 only if the response has not started; re-read the key file inside `config._place` before replacing it (two-process cold start; add a test using two threads or a pre-existing file).
- Tests for each item. The browser test follows the sandbox convention in the testing standard.

Out of scope: a database-level single-account guarantee (the retrospective lists it as dropped); Firefox text-selection in draggable budget rows (untested, noted in T023).

## Acceptance Criteria

- [ ] Each listed item has a test that fails before and passes after.
- [ ] AT-068, AT-069 and AT-071 pass unedited; no new inline script or `style=` attribute (CSP).
- [ ] Logs gain no description, amount or username.
- [ ] `factory/validate all` passes.

## Notes

- Any new route or `data-testid` goes into the design standard through Standards Additions.
