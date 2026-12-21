# Task Plan — T018: Unusual amount and new merchant checks, with the history rule

Task: T018
Run: RUN-2026-12-21-T018-PLAN
Date: 2026-12-21

## Goal

On import, a purchase more than 3x its category's median purchase amount over the previous 12 months, or a first-ever payment to a merchant over $150, gets a flag with the PRD's reason chip. Both checks run only when the database holds at least 3 calendar months of history before the transaction's date, so a first bulk import of past statements is flagged only for "couldn't categorise". Checks run at import and never re-run on older rows.

## Acceptance Criteria

- AT-054 (`test_f05_amount_over_three_times_the_category_median_is_flagged`), AT-058 (`test_f05_bulk_import_of_past_year_only_flags_uncategorised`) and AT-059 (`test_f05_new_merchant_over_150_is_flagged_once_history_exists`) are enabled by deleting the `@pytest.mark.skip(reason=PENDING_CHECKS)` decorator only, and pass. `PENDING_CHECKS` stays: the price-change test (T019) still uses it.
- Unusual amount: a purchase is flagged when its amount is strictly more than 3x the median of that category's purchases dated within 12 calendar months before it and earlier than its date. Median $50 with $210 is flagged, $150 exactly is not. No flag when the window holds no purchases. Chip text: `3× your usual <Category> spend`; params are `category` (name) and `multiple` (3).
- New merchant: the first transaction ever for that merchant name (lowest date, then id, over all rows in the database) with amount strictly over $150 is flagged. Chip: `First payment to this merchant, over $150`; param `threshold_minor` 15000. With several rows from one new merchant in one import, only the earliest counts.
- Both checks apply only where `has_history(earliest, on_date)` is true: earliest 10 Nov with 10 Feb is true, 9 Feb false. The earliest transaction is taken across the whole database, including the importing batch's rows. Month-end clamps (30 Nov + 3 months is 28 Feb). Year-spanning dates work.
- Refunds and repayments are never checked for these two reasons.
- Several reasons on one transaction all show on `/review` (an uncategorised $400 new-merchant row shows both chips).
- Re-running `flag_batch` adds nothing twice. Older rows are not re-checked when later imports add history.
- A batch of about 2,000 rows over 12 months is flagged inside 1.0 s (the dashboard performance budget), and the number of SQL statements does not grow with the row count.
- `factory/validate all` passes.

## Design

No UI, route, schema or CLI change. Chips, wording and the import-done bullets already exist (T016). This task only supplies flags and params. No Alembic revision: the `flag` table already holds `code` and `params`.

Domain API (`src/spend_tracker/domain/anomalies.py`, pure):

- `median(amounts: Sequence[int]) -> Fraction`: raises `ValueError` on an empty sequence.
- `add_months(day: dt.date, months: int) -> dt.date`: clamps to the month end (private helper or in `domain/dates.py` if one fits; Build chooses, no new module).
- `has_history(earliest: dt.date | None, on_date: dt.date) -> bool`: false for None; else `on_date >= add_months(earliest, ANOMALY_HISTORY_MONTHS)`.
- `median_window_start(on_date: dt.date) -> dt.date`: `add_months(on_date, -ANOMALY_MEDIAN_MONTHS)`.
- `is_unusual_amount(amount_minor: int, median_minor: Fraction) -> bool`: `amount_minor > ANOMALY_AMOUNT_MULTIPLE * median_minor`.
- `is_new_merchant_over(amount_minor: int, is_first: bool) -> bool`: `is_first and amount_minor > NEW_MERCHANT_MIN_MINOR`.

Thresholds (`domain/thresholds.py`, PRD Feature 5 comments): `ANOMALY_AMOUNT_MULTIPLE = 3`, `ANOMALY_HISTORY_MONTHS = 3`, `ANOMALY_MEDIAN_MONTHS = 12`, `NEW_MERCHANT_MIN_MINOR = 15000`.

Repository additions (`db/repositories/flags.py`), each one SQL statement, aggregates and filters in SQL:

- `earliest_transaction_date(session) -> dt.date | None`: `min(Transaction.date)`.
- `batch_purchases(session, batch_id) -> list[BatchPurchase]`: id, date, amount_minor, merchant, category_id, category name, ordered by date then id. Purchases only.
- `category_purchase_history(session, category_ids, start, end) -> dict[int, list[tuple[dt.date, int]]]`: purchases in those categories dated from `start` to `end` inclusive, ordered by category then date (uses `ix_transaction_category_id_date`). `start` is 12 months before the batch's earliest candidate date; `end` is the batch's latest date. The batch's own rows are included because they are already inserted.
- `first_positions(session, batch_id, min_amount_minor) -> dict[str, tuple[dt.date, int]]`: for merchants having a batch purchase over the minimum, the lowest `(date, id)` over all their rows, via `group by merchant` on a merchant `IN (subselect)`.
- `flagged_pairs(session, batch_id) -> set[tuple[int, str]]`: (transaction id, code) already present, for idempotency.

Service (`services/review.py::flag_batch`): same signature, runs in the caller's unit of work, no commit. Steps:

1. Uncategorised, as today.
2. Load `earliest`, `candidates = batch_purchases`; stop early if `earliest` is None or no candidate has history.
3. Unusual amount: group the history per category into date-sorted lists. For each candidate with `has_history`, slice the window with `bisect` on the dates (`start` inclusive to the day before the candidate's date). Skip an empty slice. Compute the median and test. Flag by category name via `add_flags`, one call per category (param `multiple` 3).
4. New merchant: for each candidate over the minimum with history and `(date, id) == first_positions[merchant]`, flag once with `{"threshold_minor": NEW_MERCHANT_MIN_MINOR}`.
5. Skip pairs in `flagged_pairs`; return the count of distinct transaction ids newly flagged. Log only counts.

The merchant "first" test uses the position, so a re-imported older statement can never make a newer row "first", and two same-day rows resolve by id.

## Approach

Compute in Python over a few bulk reads (the earliest date, the batch's purchases, the categories' history, the first-positions map). Six queries regardless of batch size, no per-row queries. Median windows are slices of date-sorted lists found with `bisect`; the worst case for 2,000 rows is well inside 1 s. The merchant check pushes the "first ever" test into one grouped query, which handles same-import duplicates and older history together. The thresholds module holds every number. The reason wording function is untouched.

Files: `src/spend_tracker/domain/anomalies.py`, `src/spend_tracker/domain/thresholds.py`, `src/spend_tracker/db/repositories/flags.py`, `src/spend_tracker/services/review.py`, plus tests. The layer rules hold: domain stays pure, services call the repository, no web change.

## Slices

1. Thresholds and the domain functions with their unit tests (`median`, `add_months`, `has_history`, `is_unusual_amount`, `is_new_merchant_over`).
2. Repository queries in `flags.py`.
3. `flag_batch` unusual-amount check plus service unit tests.
4. `flag_batch` new-merchant check, the idempotency guard and the return count, plus service unit tests.
5. Integration test for two reasons on `/review`; the performance and query-count tests.
6. Delete the skip decorator on AT-054, AT-058 and AT-059 (nothing else in the file); run `factory/validate all`; write the "(assumed)" choices into the build notes (see Decisions).

## Test Plan

- `tests/unit/test_anomalies.py` (domain, parametrised): median of odd and even counts and an empty-input error; `is_unusual_amount` with median $50 for $210 true, $150 false, $150.01 true, and a half-hundredth median; `is_new_merchant_over` $400 first true, not first false, $150.00 false, $150.01 true; `has_history` earliest 10 Nov with 10 Feb true and 9 Feb false, year-spanning (earliest 15 Dec 2025 with 15 Mar 2026), month end (31 May earliest with 31 Aug true and 30 Aug false; 30 Nov earliest with 28 Feb true, 27 Feb false; leap-year 29 Feb), `None` false. Covers the unit-test criterion.
- `tests/unit/test_review_service.py` (db_session, fake clock and PDF): unusual amount flagged with params category and 3; not flagged at exactly 3x; no flag with an empty window; rows older than 12 months excluded; refunds and repayments unchecked; no history means no flags; new merchant flagged with history and not without; two same-merchant rows in one import flag only the earliest by date then id; an earlier-known merchant in an older batch is not flagged; same-import rows count as history only through the earliest date; `flag_batch` twice adds nothing; return value counts distinct transactions; older transactions are not re-checked when a later import adds history; a statement-count assertion (SQLAlchemy `before_cursor_execute` listener) shows the same number of statements for 20 rows and 200 rows.
- `tests/integration/test_review_routes.py` (or the existing review route test file): a $400 row from an unknown merchant with no rule after prior history shows both `Couldn't categorise` and `First payment to this merchant, over $150` on `/review`.
- `tests/integration/test_flag_performance.py`: about 2,000 rows over 12 months inserted with `insert_rows`, then `review.flag_batch` timed against `BUDGET_SECONDS = 1.0`, as `test_dashboard_performance.py` does.
- Acceptance AT-054, AT-058 and AT-059 become active and pass unchanged. The price-change acceptance test stays pending for T019.

## Risks

- AT-054 expects `3×` for a 4.2x ratio. The plan shows the threshold multiple, which is what the PRD example needs.
- An uncategorised row's category is Other, so its unusual-amount median comes from other Other purchases. A noisy Other category could flag a lot. This matches the PRD wording and the review page can be cleared; QA can confirm.
- Merchant-name changes (Feature 8) after import do not re-check flags, in line with "not re-run".
- SQLite variable limits: category ids and merchants go in as subselects or short lists, not row ids, so large batches are safe.
- Deleting an import removes history; the earliest date is read fresh on every import, so no stale state.

## Decisions

Each is logged with `factory-state decision add --task T018 --stage Plan`.

- The unusual-amount chip shows the threshold multiple (3), not the real ratio: AT-054 flags 210 against a 50 median (4.2x) and expects `3×`.
- The median window is same-category purchases only, from 12 calendar months before to the day before the transaction, including earlier rows of the same import. (assumed)
- `median` returns a `Fraction`; amounts stay integer minor units.
- `has_history` clamps month ends and uses the earliest transaction of any type, including the importing batch. (assumed)
- The new-merchant threshold is 15000 hundredths for every currency, strictly over; "first" means the lowest `(date, id)` across all rows of that merchant name. (assumed)
- `flag_batch` returns the distinct transactions newly flagged and skips existing (transaction, code) pairs.

The build notes must list every "(assumed)" choice above so QA can confirm it against the PRD.
