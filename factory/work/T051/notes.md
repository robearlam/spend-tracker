# T051 notes

- Correctness pass: 2 findings. QA confirmed the empty-chart press (charts.js:62, Medium,
  non-blocking; by code reading, not reproduced in a browser) and treated the year-less narrow
  month labels as intended (recorded in decisions.md).
- QA was first dispatched by mistake with a placeholder prompt, and then resumed in the background
  and stopped. The final qa.md comes from a fresh foreground run with the findings.
- Not checked by eye: multi-series, month or year bars, dark mode.

## Follow-ups

- Make a column with no spending pressable on the Reporting chart (browser test), give the
  Reporting screens richer data, and optionally show the year on narrow month labels.
