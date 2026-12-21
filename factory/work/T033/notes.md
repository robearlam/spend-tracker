# T033 notes

- Plan advanced; Build committed b073b63 (validate all: 2228 passed, 3 docker skipped). Build went beyond plan: `insights.dismiss` applies existing subscription dismissals when looking up other entries.
- Correctness pass (medium): 7 findings (2 important, 5 nit) on the review, plus one more in the list passed to QA; all 8 given as carry-forwards. QA decision: none blocking. #1/#2 (smallest-charge rule) are plan S2 as specified, with the risk accepted in the plan. #3 low. #4/#5 as designed. #6 rejected (plan R1). #7 confirmed but text-only per plan I3. #8 rejected (already fixed by Build).
- QA verdict: Pass With Minor Issues (validate all 5/5).

## Follow-ups
- Pick the month's charge nearest the run amount in `monthly_charges`, surface a same-month price rise, feed "12 months" from one constant, and check the saved id is in `snapshot.ids` in `review_save`.
