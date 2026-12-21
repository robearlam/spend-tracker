# QA Review — T033: Review and insights tidy-up

Task: T033
Run: RUN-2026-12-21-T033-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test 2228 passed / 3 Docker skipped, screens 19 passed). No file under `tests/acceptance` changed in the diff (AT-054 to AT-072 unedited and passing). No `.github/` file appears in the diff stat.

## Acceptance Criteria Review

- R1 (unknown flag code): `services/review.py::_items` wraps `FlagReason(...)`/`reason_text` in a narrow `except (ValueError, KeyError, TypeError)`, logs only the code, and continues. Tests in `test_review_service_tidy.py` and `test_review_routes.py`. Met.
- R2 (stale siblings): the route snapshots the page, then `sibling_changes` yields removed and changed ids. `_reviewed.html` emits `hx-swap-oob="delete"` for removed cards and re-renders changed cards with `oob`. The vendored htmx is 2.0.11 per the build record, which supports `delete`. Met.
- R3 (repayment drops flags): `_apply_type_change` calls `review.drop_flags` on a change to repayment, which covers edit and revert. Met.
- R4 (pager and Reload URL): `#review-pager` is always rendered. It is blanked out of band in the empty and reload states, and Reload uses `_page_url(page_number)`. The non-HTMX path still returns 303. Met.
- R5: comment-only change in `macros/nav.html`. Met.
- I1: `in_fee_category` is removed from the dataclasses and the SQL, and `mypy` is clean. Met.
- I2: `history_note()` is derived from `INSIGHTS_MIN_MONTHS`, carried on the report, and rendered by the template. Text is unchanged. Met.
- I3: caption and Potential saving sub-line now name "12 months to <Month YYYY>". Test ids and amounts are unchanged. Met.
- I4: no code change, as the plan allows. Regression tests added: a `FEES_KEY` pin and a service dismiss/restore round trip. Met.
- S1: `subscription_groups` and `covered_merchants` are split out, and covered price rises are left out of the ranked list. The Price rises card and row percentage still show them. A total-equals-sum test is present. The "price rise that is also a new subscription" case is argued unreachable in the build record (a rise needs 3 earlier charges; "new" allows at most 2). That is plausible, and `covered_merchants` is unit-tested for new notes. Met.
- S2: spike rule in `monthly_charges` and sustained-rise check in `find_price_rise`, with unit tests for each plan scenario, including the PRD Netflix case. Met.
- S3: both dead filters are removed. Met.

Check on the changed existing test: the plan's Test Plan (test_recurring.py bullet) explicitly says to update any `monthly_charges` test that encodes "largest wins" for an out-of-band pair. The 500 vs 900 pair was out of band, so the change to 860 vs 900 is justified and keeps the tie-to-lowest-id intent.

Check on the `review-pager` hook: the plan's Design section names it, and the build record lists it under Standards Additions. Justified.

Check on the one change beyond the plan: `insights.dismiss` now applies subscription dismissals when it looks up non-subscription entries. A test found a real 404 without it. It is small and contained, and correct. Accepted.

## Correctness Pass Findings

1. `recurring.py:126`, smallest charge picked when the largest is out of band (16.99 plus a 0.50 side charge gives 0.50): confirmed as behaviour, but it is exactly what plan S2 specifies and Risks accepts. Spec question, non-blocking. Decision recorded. It appears below as a follow-up.
2. Same file, a genuine rise in the same month as the old charge is hidden until next month: same rule and same resolution. Plan Risks says a one-charge-month rise cannot be told apart from a spike. Non-blocking.
3. `routes/review.py:119`, stale or out-of-range `page`: confirmed as a theoretical edge only. The snapshot clamps the same way `review_items` does. A mismatch needs the list to change between render and save. The worst outcome is a no-op OOB delete of an id the browser does not show, or a re-render of a card that is not on screen (htmx ignores an OOB target that is absent). The saved id is always removed or replaced by the main swap. Non-blocking, Low.
4. Recategorised sibling cards re-render and lose a typed note or keyword: confirmed, but the plan specifies in-place re-render. Non-blocking, Low.
5. Pager shows a stale range or total while cards remain: confirmed, but the plan blanks the pager only in the reload and empty states. Non-blocking, Low.
6. Unknown-code flags skipped, broad except, and a card with only unknown flags shows no reason: all as designed in plan R1 and Decisions. Rejected as a defect.
7. "12 months" hardcoded in two templates and applied to every kind: confirmed. Plan I3 specifies caption text only. Non-blocking, Low. See follow-up.
8. `dismiss` and `RecommendationNotFoundError` after the subscription was dismissed: rejected. The new code applies subscription dismissals in `dismiss` for non-subscription kinds, so the rise is found. The tidy-up test that exposed it passes. A covered rise has no dismiss control by design (plan Risks).

## Issues

No blocking issues.

Non-blocking:

1. Low. `monthly_charges` represents a month by its smallest charge when a larger one is out of band, so a small side charge beside a real subscription can break its amount tolerance (finding 1). Non-blocking because it is the specified, accepted behaviour.
2. Low. A same-month genuine rise is not seen until the next month (finding 2). Same reason.
3. Low. Review save snapshot is keyed on the posted `page` and not checked for containing the saved id (finding 3). Harmless in practice.
4. Low. OOB re-render of a recategorised sibling discards typed note and keyword in that card (finding 4). Specified by the plan.
5. Low. "12 months" is written in two templates and could be fed from one constant (finding 7). Cosmetic.

## Test Coverage Review

- Every criterion has a test that would fail without the change. Unit tests cover R1, R2 helpers, R3, I1, I2, S1 and S2. Integration tests cover the route behaviour for R1 to R4, I2 and I3. Dismiss and restore for I4 is covered, and a browser test is added for R2.
- No new or changed acceptance test defines its own stand-in of an internal interface. The acceptance directory is untouched, so the D-044 check does not apply.
- Contract check: only `tests/unit/test_recurring.py` changed an existing assertion (the superseded "largest wins" out-of-band pair, as the plan directs). No active acceptance assertion was weakened.
- Not run: the 3 Docker tests (they need `SPEND_TRACKER_DOCKER_TESTS=1`). No T033 criterion depends on them.
- Screens: no mockup change and no new screen. `factory/validate screens` passes (19). I did not compare the screens image by image because the task adds no visual component beyond text and a wrapper div.

## Follow-ups

Candidate follow-up task (one): "Subscription amount and caption polish". Choose a month's representative charge as the one nearest the merchant's run amount, so a small side charge no longer replaces the subscription charge. Surface a same-month rise. Feed "12 months" from one constant in `domain/insights.py`. Check that the saved id is in `snapshot.ids` in `review_save`.
