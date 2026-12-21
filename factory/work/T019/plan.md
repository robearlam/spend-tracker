# Task Plan — T019: Recurring payment price-change check

Task: T019
Run: RUN-2026-12-21-T019-PLAN
Date: 2026-12-21

## Goal

On import, a purchase from a merchant that has been charged about monthly, and whose amount differs from its latest earlier charge by more than 10%, is flagged for review with the chip `Recurring payment increased 12%` (or `decreased 12%`). The recurrence detection and two small amount/month helpers are written once in the domain layer so the Insights subscriptions audit (T022) can reuse them.

## Acceptance Criteria

- AT-055 (`test_f05_recurring_payment_price_change_is_flagged` in `tests/acceptance/test_f05_anomalies.py`) has its `@pytest.mark.skip` decorator deleted and nothing else changed, and it passes. In it, the single review item (July, 18.99) carries `recurring payment increased 12%`; the six earlier 16.99 rows stay unflagged.
- `domain/recurring.py` is pure and holds: recurrence detection, the latest earlier amount, `similar_amount(a, b, tolerance_percent)`, `percent_change`, and a `group_by_month` helper. None of it uses flag wording.
- Constants in `domain/thresholds.py` with PRD names in comments: `RECURRING_MIN_CHARGES = 3`, `RECURRING_GAP_DAYS_MIN = 25`, `RECURRING_GAP_DAYS_MAX = 35`, `PRICE_CHANGE_PERCENT = 10`.
- Unit tests: 16.99 x6 then 18.99 gives `increased 12%`; 16.99 then 15.00 gives `decreased 12%`; exactly 10% is not flagged; only two earlier charges is not recurring; a 40-day gap is not recurring; two charges in the same month are not recurring; a Dec to Jan boundary is recurring.
- A purchase can carry both `unusual_amount` and `price_change`. The Review page lists both chips.
- The check runs only where `has_history` is true for the purchase's date, only on import (inside `flag_batch`), only for purchases (refunds and repayments neither flag nor count in the series), and never twice for the same transaction.
- `factory/validate all` passes.

## Design

No UI, route, template, schema or CLI change. The reason chip text (`reason_text` for `FlagReason.PRICE_CHANGE`, reading `params["change_percent"]`), the import-done bullet and the chip rendering on Review already exist from T016. The stored flag is code `price_change`, params `{"change_percent": <signed int>}`. No migration: the `flag` table is unchanged.

Domain API (`src/spend_tracker/domain/recurring.py`):

- `similar_amount(a_minor: int, b_minor: int, tolerance_percent: int) -> bool`: True when `abs(a - b) * 100 <= tolerance_percent * b` (relative to `b`, the earlier amount; integer arithmetic only; `b <= 0` gives `a == b`).
- `percent_change(new_minor: int, earlier_minor: int) -> int`: signed whole percent, `round-half-away-from-zero` of `(new - earlier) * 100 / earlier`, in integer maths. 18.99 vs 16.99 gives 12, and 15.00 vs 16.99 gives -12.
- `group_by_month(charges: Iterable[tuple[date, int]]) -> dict[tuple[int, int], list[int]]`: amounts keyed by `(year, month)`, in input order. Used by T022; not used by this check.
- `latest_recurring_amount(earlier: Sequence[tuple[date, int]]) -> int | None`: `earlier` is one merchant's earlier purchases, oldest first. Returns the latest amount when the last `RECURRING_MIN_CHARGES` charges have each consecutive gap within 25 to 35 days inclusive, else None (also None for fewer than 3 charges).
- `is_price_change(new_minor, earlier_minor) -> bool`: `not similar_amount(new, earlier, PRICE_CHANGE_PERCENT)`.

## Approach

The check goes into `flag_batch` after the new-merchant step, inside the existing `if candidates:` block, so it shares the `has_history` filter and the `existing` set (`flagged_pairs`) that make a second call a no-op.

- New query in `db/repositories/flags.py`: `merchant_purchase_history(session, batch_id) -> dict[str, list[tuple[dt.date, int, int]]]`. One statement returns `(merchant, date, id, amount_minor)` for every purchase whose merchant appears among the batch's purchases (a `merchant IN (subquery)` as `first_positions` does, so there is no bind-variable limit). It is ordered by merchant, date, id. Rows from the batch itself are included, so a bulk import's earlier months count as earlier charges.
- New `_price_changes(session, batch_id, candidates)` in `services/review.py`: loads that history once. For each candidate it finds its own `(date, id)` in the merchant's list with `bisect_left` on a key list, takes the previous `RECURRING_MIN_CHARGES` rows (a 3-row slice, so no quadratic copying), calls `latest_recurring_amount`, and when the result is not None and `is_price_change` holds, yields `(purchase.id, percent_change(...))`. No per-row queries.
- `flag_batch` adds a flag per hit, skipping `(id, "price_change")` pairs already in `existing`, with params `{"change_percent": n}`. `add_flags` takes one params dict per call, so hits are grouped by percent value, one `add_flags` call per distinct percent. Hits are added to `flagged` so the returned count stays a count of distinct transactions.
- "Earlier" means strictly before in `(date, id)`, so two same-day charges order deterministically.
- The check is not required to see a monthly gap between the earlier charge and the new one. The task text defines recurrence from earlier charges only.
- Layers: the pure code is in `domain/`, SQL in `db/repositories/`, orchestration in `services/`. No `web/` change. Money is integer `*_minor` throughout; the percent is computed with integers, no float.

Files: `src/spend_tracker/domain/recurring.py` (new), `src/spend_tracker/domain/thresholds.py`, `src/spend_tracker/db/repositories/flags.py`, `src/spend_tracker/services/review.py`, `tests/acceptance/test_f05_anomalies.py` (decorator only).

## Slices

1. Thresholds plus `domain/recurring.py` with unit tests (`tests/unit/test_recurring.py`), table-driven.
2. Repository query `merchant_purchase_history`.
3. `_price_changes` and its wiring in `flag_batch`, with service unit tests.
4. Integration test: two reasons on `/review`.
5. Delete the skip decorator on AT-055; run `factory/validate all`.

## Test Plan

- `tests/unit/test_recurring.py` (domain, `parametrize`):
  - `similar_amount`: exactly 10% is similar, 10.01% is not, and a zero earlier amount is handled.
  - `percent_change`: 1699 to 1899 gives 12, 1699 to 1500 gives -12, and rounding is half away from zero.
  - `latest_recurring_amount`: six monthly charges give the latest amount; two charges give None; one 40-day gap in the last three gives None; two charges in the same month give None; Dec 5 to Jan 5 to Feb 5 is recurring (year boundary); a 25-day and a 35-day gap are recurring (inclusive); a 24-day and a 36-day gap are not; an old irregular charge before three regular ones does not matter.
  - `group_by_month`: two charges in one month land in the same key, and Dec and Jan are separate keys.
- `tests/unit/test_review_checks.py` or `test_review_service.py`, using the existing helpers with `db_session` and `FakeClock`:
  - 16.99 x6 then 18.99: flagged with params `{"change_percent": 12}`.
  - 16.99 then 15.00: flagged with `-12`.
  - Exactly 10% (10.00 then 11.00): not flagged.
  - No history (the batch is under three months from the earliest row): not flagged.
  - A refund in the series is ignored; a refund as the new row is not checked.
  - Calling `flag_batch` twice adds one flag only.
  - A price-change hit counts once in the return value when the row is also unusual.
- Integration (`tests/integration/test_review_routes.py`): a purchase that is both more than 3x its category median and a recurring price change shows both chips on `/review`, in `REASON_ORDER`.
- `tests/integration/test_flag_performance.py`: the existing ~2,000-row batch test must still pass inside its budget. Add a recurring merchant to its data if it has none.
- Acceptance: AT-055 enabled as above. The other F5 acceptance tests must still pass, including AT-058/AT-059 (no flags from the bulk import).

## Risks

- Ambiguity of "consecutive gaps each 25 to 35 days" over the whole history versus the last three charges. The plan takes the last three, so a long-running subscription is not disqualified by an old one-off charge. It is recorded as a decision for QA.
- Recurring merchants with variable amounts (utilities) flag on every import if their bills are monthly and differ by more than 10%. This is the PRD's behaviour. Flags are one-time and per import.
- Several category-colliding merchants that share a normalised name could be treated as one series. That is inherent to using `merchant`.
- A bulk import flags nothing for the first three months because of `has_history`; AT-055 relies on the July row being 6 months after the earliest. This is verified by the acceptance test.

## Decisions

- Recurring means the last 3 earlier purchases from the merchant have every consecutive gap 25 to 35 days inclusive — the task's "(assumed)" rule, read on the trailing run so an old irregular charge does not disable detection and slicing 3 rows stays cheap.
- "Earlier" is strictly before by `(date, id)`, including rows of the same import — a bulk import must see its own earlier months (AT-055's six months are imported in one batch before July), and the tiebreak makes same-day order deterministic.
- The new charge's own gap to the previous one is not tested — the task defines recurrence from earlier charges only, and keeping to it avoids silently narrowing the PRD.
- `similar_amount` is relative to the earlier amount with integer maths, and the flag fires when the amount is not similar at 10%, so exactly 10% is not flagged — the task says "more than 10%" and money must not use floats.
- The displayed percent is the signed change rounded half away from zero, while the threshold is tested on the exact ratio (a 10.4% change flags and shows 10%) — the PRD example shows 11.8% as 12%, and the exact test is the one that keeps "exactly 10%" unflagged.
- Hits are grouped by percent value for `add_flags`, one call per distinct value — the existing helper takes a single params dict per call, so this avoids changing its signature or looping per row.
