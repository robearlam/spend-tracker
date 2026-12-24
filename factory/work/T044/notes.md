# Orchestrator notes: T044

## Review
- Correctness pass (medium): 3 findings. QA confirmed all 3 as non-blocking: 1 Medium (stale card), 2 Low.
- QA verdict: Pass With Minor Issues. QA reran `factory/validate all`: passed.
- The QA prompt named `review.md`, but the expected artifact is `qa.md` (orchestrator error). Both exist with the same content.
- Installer tests that need Docker did not run; no T044 criterion depends on them.

## Carry-forward for T047
- `delete_visible` (transactions repository) is meant for reuse.
- If T047 reuses the delete dialog, avoid an `hx-target` computed from current data (see finding 1 in `qa.md`).

## Follow-ups
- Tidy Delete on Review:
  - Make the dialog's Delete work from a stale card (changed in another tab or by an import), with a browser test. Today nothing is sent and no message shows; a reload recovers.
  - After a delete or hide, move focus to a sensible place such as the next card.
  - Restore the two missing spaces in template comments (`review/_card.html`, `review/_group.html`).
