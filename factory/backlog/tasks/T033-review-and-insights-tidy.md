# T033 — Review and insights tidy-up
Epic: E10
Milestone: M3
Depends on: T022, T017
Size: M
Priority: 350
Acceptance tests: None

## Summary

The Review and Insights pages stop failing or double counting in the corners that M2's QA found, with no change to behaviour the acceptance tests freeze.

## Scope

In scope:
- **Review (T016, T017 follow-ups):** an unknown flag code in `services/review.py` is skipped or shown with generic text, never a 500; after "Always categorise" on a card, a sibling card for the same merchant is removed or marked stale (add a test with two same-merchant cards); a transaction edited to type repayment loses its flag; the pagination nav is right in the reload state. Replace the badge's raw `text-[10px]` with a token if one fits, otherwise leave it and say why.
- **Insights tidy (T020 follow-up):** use or delete `in_fee_category`; derive the "needs three months" message from `INSIGHTS_MIN_MONTHS`; label each saving as covering the 12 months to the selected month; add a stable key for the fees recommendation so it can be dismissed.
- **Subscriptions (T022 follow-up):** remove the double count in the headline total where a price rise and a call-out or new-subscription entry cover the same merchant; make `find_subscription` and `find_price_rise` ignore a single one-off spike; delete the dead category filter in `services/insights.py`. Existing Insights acceptance tests (AT-061 to AT-072) must pass unedited; if fixing the double count would change one, stop and report it.
- Unit and integration tests for each item.

Out of scope: the PRD rulings on cadence ("roughly monthly"), same-day rows in the median and refunds as a merchant's first row (they are in the retrospective's questions for the human); new recommendation types.

## Acceptance Criteria

- [ ] Each listed item has a failing-before, passing-after test.
- [ ] AT-054 to AT-072 pass unedited.
- [ ] The Insights total equals the sum of the saving amounts listed (a test for a merchant with both a price rise and an audit entry).
- [ ] `factory/validate all` passes.

## Notes

- If a Jinja or HTMX change alters a `data-testid` or hook, update `factory/standards/design-standard.md` section 6 via Standards Additions.
