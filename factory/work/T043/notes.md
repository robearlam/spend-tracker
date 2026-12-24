# T043 notes

- Both departures from ADR-012 (`near-end` trigger, dropping off-screen swaps) were confirmed in a
  browser by Build. ADR-012's wording is now out of date.
- Correctness pass (medium): 3 findings. QA confirmed all 3 as non-blocking (the no-JavaScript one
  only for a stale page). Verdict: Pass With Minor Issues.
- Carry-forward to T044: a delete made while a load is in flight hits the same race as a save (the
  in-flight load can bring back a removed or out-of-date card).
- Not verified: Docker and installer tests (not run in the sandbox).

## Follow-ups

Continuous Review list polish:

- After a save made while a load is in flight, discard that load and ask again, and test it. Today a
  stale card can appear, and marking it reviewed can restore its old category and learn a rule (Medium).
- Keep keyboard focus on the first new card after Load more payments and Try again.
- Without JavaScript, render a refused card even when it is not on offset page N.
- Assert the loading indicator while a load is held.
