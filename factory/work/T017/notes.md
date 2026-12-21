# T017 notes

- Correctness pass: 5 findings (2 important, 3 nit). QA confirmed #1 (undo after category change doesn't restore card), #2 (stale sibling cards after "Always categorise"), undo-without-flag and stale pagination nav as non-blocking; rejected the note-before-raise nit. htmx 400 swap is configured in base.html.
- QA verdict: Pass With Minor Issues; validate all re-run passed.

## Follow-ups
- Stale sibling cards after "Always categorise", Undo consistency after a category change, flag check on Undo, stale pagination nav in the reload state. Add a test for two same-merchant cards with "Always categorise".
