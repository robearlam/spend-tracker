# T051 notes

- Correctness pass: 2 findings. QA confirmed the empty-chart press (charts.js:62, Medium,
  non-blocking; by code reading, not reproduced in a browser) and treated the year-less narrow
  month labels as intended (recorded in decisions.md).
- QA was first dispatched by mistake with a placeholder prompt, and then resumed in the background
  and stopped. The final qa.md comes from a fresh foreground run with the findings.
- Not checked by eye: multi-series, month or year bars, dark mode.

- CI failed on the docker job's installer tests (upstream 503 on fetches from GitHub). Build fix
  pass 37d839d adds bounded curl retries in test support only. Not verified locally (needs Docker
  and network); CI has to confirm. The rollback test's cause is inferred, not seen in the log.
- Second correctness pass: 4 findings. QA: empty-chart press confirmed (Medium, non-blocking);
  stuck pointer confirmed (Low); tap-navigates is a spec question, per ADR-014; piped-retry
  rejected for shipped scripts (community functions not checked). QA-2 passed with minor issues.

## Follow-ups

- `ct/spend-tracker.sh` exits 0 having done nothing if its first fetch fails (predates T051; the
  line follows the community template, ADR-010).

- Make a column with no spending pressable on the Reporting chart (browser test), give the
  Reporting screens richer data, and optionally show the year on narrow month labels.
