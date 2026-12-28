# T054 notes

- Correctness pass: 2 findings. QA confirmed both as non-blocking: phone header wrap (pre-existing,
  not worsened) and case-only merchant spellings (by reading the code, not run).
- QA verdict: Pass With Minor Issues.
- Not verified: dark mode (checked by code only); the mockup has no Recommendations card, so the new
  block has no visual target.
- `qa-review.md` in this folder is a stray duplicate of `qa.md`, the real review. Removing it was
  denied by the session's permissions; it can be deleted.

## Follow-ups

Insights tidy-up:
1. At 390 px, recommendation titles and details wrap about one character per line because the saving
   column does not shrink (`insights/_recommendation.html`, header row). Stack the saving below the
   title and check `insights-phone.png`. Worth doing soon: it affects normal phone use.
2. Group merchants by `merchant_key` in the increase breakdown, with a test; decide whether risers and
   Reporting should match.
