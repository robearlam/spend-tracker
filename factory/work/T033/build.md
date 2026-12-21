# Build Record — T033: Review and insights tidy-up

Task: T033
Run: RUN-2026-12-21-T033-BUILD
Date: 2026-12-21

## Summary

Implemented all slices of the plan (R1 to R5, I1 to I4, S1 to S3).

Review
- R1: `_items` skips a flag whose code or params cannot be worded and logs a warning with the code only.
- R2/R4: the route snapshots the page before the save (`page_snapshot`) and diffs after (`sibling_changes`). The HTMX answer deletes resolved siblings out of band (`hx-swap-oob="delete"`, supported by the vendored htmx 2.0.11) and re-renders recategorised siblings in place. The pager (`#review-pager`, always rendered) is blanked in the reload and empty states, and Reload points at the current page.
- R3: `_apply_type_change` drops the transaction's flags on a change to repayment (via `review.drop_flags`).
- R5: Jinja comment in `macros/nav.html`; `text-[10px]` kept.

Insights
- I1: `in_fee_category` removed from `FeeRow`, `FeeCharge` and the `fee_candidates` select.
- I2: `history_note()` in `domain/insights.py` builds the text from `INSIGHTS_MIN_MONTHS`; `InsightsReport.history_note` carries it; the template renders it. Searched `src/` and `tests/`: the literal appeared only in `insights/_content.html` (the dashboard has no copy); tests assert the unchanged text.
- I3: caption "estimated saving, 12 months to <Month YYYY>" and the same period in the Potential saving sub-line. No other "estimated saving" text exists.
- I4: no code change. The fees key was already `fees`; existing route tests already cover dismiss, gone, restore, back. Added a domain pin of `FEES_KEY` and a service round trip.

Subscriptions
- S1: `subscription_groups` and `covered_merchants` split out; the ranked list leaves out a price rise whose merchant sits in a call-out or new note. The Price rises card and row percentage still show it.
- S2: `monthly_charges` uses the smallest charge when a month's largest is outside the tolerance band above its smallest; `find_price_rise` skips a higher charge the selected month has fallen back from and keeps scanning older months.
- S3: both dead `category_id in categories` filters removed.

One change beyond the plan: `insights.dismiss` now applies the existing subscription dismissals when it looks up non-subscription entries. Without it, a price rise that only becomes listed because its subscription was dismissed returned 404 on dismiss (found by `test_with_every_recommendation_dismissed_the_card_shows_the_empty_line_and_no_link`).

## Files Changed

Source
- src/spend_tracker/db/repositories/flags.py (`delete_for_transaction`, `open_category_ids`)
- src/spend_tracker/db/repositories/insights.py (drop `in_fee_category`)
- src/spend_tracker/domain/insights.py (`history_note`, `subscription_groups`, `covered_merchants`, drop field)
- src/spend_tracker/domain/recurring.py (spike rule, sustained rise, `_close`)
- src/spend_tracker/services/insights.py (history note, covered filter, dead filters, dismiss)
- src/spend_tracker/services/review.py (skip unknown reasons, `PageSnapshot`, `SiblingChanges`, `page_snapshot`, `sibling_changes`, `drop_flags`)
- src/spend_tracker/services/transactions.py (drop flags on repayment)
- src/spend_tracker/web/routes/review.py (snapshot, sibling context, `_list_state`)
- src/spend_tracker/web/templates/review/_card.html, _reviewed.html, index.html
- src/spend_tracker/web/templates/insights/_content.html, _recommendation.html
- src/spend_tracker/web/templates/macros/nav.html

Tests
- tests/unit/test_review_service_tidy.py (new)
- tests/unit/test_recurring.py, test_insights_domain.py, test_insights_service.py
- tests/integration/test_review_routes.py, test_insights_routes.py, test_review_browser.py

No acceptance file changed (`git diff --stat tests/acceptance` is empty). No CI, dependency or schema change.

## Validation Evidence

- `factory/validate all`: PASS (5/5)
  - lint: PASS (ruff, format, lint-imports 4 kept, bandit, repo hygiene)
  - typecheck: PASS (mypy strict, 236 files)
  - build: PASS
  - test: PASS, 2228 passed, 3 skipped (Docker tests, need SPEND_TRACKER_DOCKER_TESTS=1)
  - screens: PASS, 19 passed
- AT-054 to AT-072 (`test_f05_anomalies.py`, `test_f06_dashboard.py`, `test_f07_insights.py`) pass unedited.
- An earlier `factory/validate test` run failed 11 tests (the `FeeCharge` helper signature, a "largest wins" assertion that encoded the S2 bug, and the dismiss issue above); all fixed. Validate-fix rounds used: 2 of 3.

## Acceptance Tests Enabled

None. This task keeps AT-054 to AT-072 green and turns none on.

## Assumptions and Follow-ups

- S1 test for "a price rise that is also a new subscription" is not written at the service level: a rise needs three earlier monthly charges, and a "new" subscription has at most two before the selected month, so the case cannot occur. `covered_merchants` covers new notes at the domain level.
- A reload state on page 1 is only reachable when other cards on the page resolve (for example a rule that clears all fifty). That case is tested.
- `test_a_month_keeps_its_largest_charge...` was updated: its out-of-band pair (500 vs 900) encoded the old "largest wins" behaviour; it now uses an in-band pair, with new tests for the spike rule.
- The unknown-reason card with no other reason shows no chips but still counts.

## Standards Additions

- `data-testid="review-pager"` (and `id="review-pager"`) on the Review page pagination wrapper.
