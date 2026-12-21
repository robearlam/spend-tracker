# T020 orchestrator notes

- Plan and Build passed. Build commit 6b8efdb; `factory/validate all` 5/5 per the build record.
- Correctness pass (code-review medium): 5 findings, all nits. Passed to QA as carry-forwards to confirm or reject:
  1. `web/templates/insights/index.html:28` hard-codes "3 months" while the gate uses `INSIGHTS_MIN_MONTHS`.
  2. `domain/insights.py:71` `FeeCharge.in_fee_category` is populated but never read.
  3. `web/formatting.py:95` `insight_text` swallows format errors and returns the raw template.
  4. `services/insights.py:87` the fees category is found by the lowercase name "fees & interest", not a stable key.
  5. `services/insights.py:107` the yearly saving is a 12-month total, but the detail text only describes the selected month.
- QA decisions: all 5 confirmed as non-blocking nits (Pass With Minor Issues). Item 5 was resolved as a spec question and logged in the decision log.

## Follow-ups
- Tidy-up task: use or drop `in_fee_category`, derive the history message from `INSIGHTS_MIN_MONTHS`, label the saving as the 12 months to the selected month, and add a stable key for the fees category.
