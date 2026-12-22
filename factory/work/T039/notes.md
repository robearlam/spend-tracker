# T039 orchestrator notes

- Correctness pass: 5 findings. QA confirmed 1, 2, 4 and 5 and rated 3 plausible; all non-blocking
  (1 and 2 are spec questions against ADR-010). Verdict: Pass With Minor Issues.
- QA was dispatched with the wrong artifact path (`review.md`); `qa.md` is the review. `review.md` is an identical
  leftover copy; removing it was denied by the session's permissions, so it can be deleted.

## Not verified

- AT-102 to AT-106 have never run (no Docker locally). CI's `docker` job is their first run and is
  not the required check, so a merge does not show they passed. Read that job's result.
- Install and update are not confirmed on real Proxmox.

## Follow-ups

- Harden the Proxmox update's interruption handling (qa.md issues 1 to 5), with container tests for
  a leftover `.previous` folder and a failed download. Issue 1 can lose data entered after an
  interrupted update: set the live database aside before restoring on that path.
