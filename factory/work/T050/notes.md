# T050 notes

- Correctness pass (medium): 2 nits. QA confirmed the dot overlap (non-blocking, Low) and rejected the hidden-rows empty state (follows ADR-011; decision logged).
- QA: Pass With Minor Issues, no blocking issues.
- Not checked by eye: dark mode, tablet icon sidebar, phone drawer, custom range view, category dot.
- The QA dispatch named `review.md` by mistake; `qa.md` is the real review and `review.md` is an identical copy.

## Follow-ups

- Stop the category dot painting over the phone top bar (`isolate` on the wrapper; same pattern on the Transactions search icon).
- Reporting browser test: choose a category, check address and dot, no console errors, light and dark, phone and tablet.
- From the T049 review: test that the Transactions range form keeps the category.
