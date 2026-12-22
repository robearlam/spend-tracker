# T041 notes

- Correctness pass (medium): 4 findings. QA confirmed 1 (two quick Hides in one card), 2 (pre-existing: blank list after clearing a full page) and 4 (duplicate button names); 3 (Undo returns to page 1) is as specified. None blocking.
- QA artifact is `qa.md`. The orchestrator's dispatch named `review.md` in error.
- QA did not run the Docker or installer tests.

## Follow-ups

- Review card hide polish: block a second press in a card while a hide is in flight (e.g. `hx-sync`), with a browser test; show the reload note when no card the browser holds is left (also Mark reviewed); add the date to each row Hide `aria-label`; assert the visible member's note and reviewed state in the stale group save test.
