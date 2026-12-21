# Task Plan — T033: Review and insights tidy-up

Task: T033
Run: RUN-2026-12-21-T033-PLAN
Date: 2026-12-21

## Goal

The Review and Insights pages stop failing or double counting in the corners M2's QA found: an unknown flag code no longer 500s, saving a card no longer leaves stale sibling cards or a stale pager, a transaction edited to a repayment loses its flags, and the Insights headline total equals the sum of the savings listed. Behaviour the acceptance tests freeze (AT-054 to AT-072) does not change.

## Acceptance Criteria

Each item has a test that fails before the change and passes after (deletions of dead code are covered by the updated existing tests failing to compile or run against the old signature, plus mypy/ruff).

Review (T016/T017 follow-ups)
- R1. A `Flag` row with a code that is not a `FlagReason` (or with params the wording cannot use) never raises: `review.review_items` and `review.review_card` skip that reason, log a warning with the code only, and the card still renders with its other reasons. `GET /review` returns 200.
- R2. After "Always categorise" on a card (HTMX), every other card on the same page that the rule resolved is gone from the page: the response removes it out of band, the badge/remaining count matches the database, and posting the removed card again returns 404 only if it truly is no longer open. A sibling that stays open (it has another flag) but whose category the rule changed is re-rendered in place with the new category. Test with two cards of the same merchant.
- R3. A transaction edited (or reverted) to type repayment carries no flag afterwards, so it is not in the Review list or the badge count. Editing it back to a purchase does not resurrect flags.
- R4. In the "reload" and "empty" states of the HTMX save response, the pagination nav (range text and Previous/Next links) is removed out of band, and the "Reload" link points at the current page (`/review?page=N`, or `/review` for page 1), not always page 1. A plain (non-HTMX) save and a normal GET are unchanged.
- R5. The badge's `text-[10px]` stays: there is no 10 px token (the smallest, `--text-xs`, is 12 px and would overflow the 16 px badge). A Jinja comment in `macros/nav.html` says so. No behaviour change.

Insights (T020 follow-up)
- I1. `in_fee_category` is deleted from `FeeRow`, `FeeCharge` and the `fee_candidates` select (it was computed and never read). The fees recommendation is unchanged.
- I2. The "Import at least 3 months of statements for recommendations" text is built from `INSIGHTS_MIN_MONTHS` in one place (`domain/insights.py`) and the template renders `report.history_note`. With the shipped value the text is identical (AT for F7 "less than three months" unchanged). Changing the constant in a test changes the message.
- I3. Each recommendation's saving caption reads "estimated saving, 12 months to <Month YYYY>" (selected month), and the Potential saving panel's sub-line says the same period. The `recommendation-saving` and `insights-total` test ids and their text (`$24/year`, `$1,764/year`) are unchanged.
- I4. The fees recommendation already has the stable key `FEES_KEY = "fees"` and the existing dismiss route and form accept `kind=fees, key=fees`. Confirm with a test (dismiss, gone, restore, back) and a unit assertion pinning the key; change code only if the test shows it fails.

Subscriptions (T022 follow-up)
- S1. Headline total has no double count: when a price rise's merchant is inside a category call-out or a "new this quarter" note, the price-rise recommendation is left out of the ranked list (the call-out's annual cost already includes the higher price). The "Price rises" card and the subscription row's rise percentage still show it. `total_saving_minor` equals the sum of the listed `saving_minor` values (test: a merchant with a price rise that is also in a call-out, and one that is also a new subscription).
- S2. `find_subscription` and `find_price_rise` ignore a single one-off spike:
  - a month in which the merchant has several charges and the largest is more than the tolerance band above the smallest uses the smallest as the month's charge (the larger ones are one-offs);
  - a price rise is reported only if the selected month's charge is still at the risen level (within the tolerance band of the higher charge); a higher charge that fell back is skipped and the scan continues to older months instead of returning None. A rise in the selected month itself (the PRD Netflix example, one higher charge) is unchanged.
- S3. The dead category filter in `services/insights.py` is removed: the `category_id in categories` checks in `_history_items` and in the `lines` comprehension of `_subscription_items` (every transaction's category exists by foreign key). Output unchanged.
- All: AT-054 to AT-072 pass unedited. If any would change, stop and report. `factory/validate all` passes.

PRD acceptance tests this task keeps green (turns on none): AT-054 to AT-072 (Features 5 and 7).

## Design

UI (server-rendered; no new screens, no mockup change).

- `review/index.html`: wrap the pagination `<nav>` in `<div id="review-pager" data-testid="review-pager">`, rendered even when there is no nav (empty div) so an out-of-band swap always has a target.
- `review/_reviewed.html` (HTMX answer to Mark reviewed / category change). Inputs now: `removed_ids`, `changed_cards`, `reload_url`, `list_state`.
  - For each removed id: `<div id="review-card-{{ id }}" hx-swap-oob="delete"></div>`.
  - For each still-open, recategorised sibling: render `_card.html` with `oob=true`; the root `<article>` gets `hx-swap-oob="true"` when `oob` is set.
  - When `list_state` is `empty` or `reload`: also `<div id="review-pager" hx-swap-oob="true"></div>`; the reload note's link uses `reload_url`.
- `insights/_recommendation.html`: caption `estimated saving, 12 months to {{ report.month | month_label }}`. `insights/_content.html`: history note text from `report.history_note`; total panel sub-line adds the period.
- `macros/nav.html`: comment only (R5).
- Test hooks: new `id`/`data-testid` `review-pager`, additive; no existing `data-testid` changes. If `factory/standards/design-standard.md` lists page hooks, add `review-pager` via Standards Additions (the skill copy has no section 6).

API contract: no new routes; no changed request fields. `POST /review/{id}` HTMX response body changes as above; non-HTMX path unchanged (303).

Data model: no schema change, no migration.

CLI: none.

Service surface (new or changed):
- `services/review.py`
  - `_items`: skip unknown or unwordable reasons (R1). Log `logger.warning("Skipping unknown flag code %s", code)`; never log params.
  - `PageSnapshot(ids: tuple[int, ...], categories: dict[int, int])` and `page_snapshot(session, page) -> PageSnapshot` (ids and category ids of the cards on that page, clamped like `review_items`).
  - `SiblingChanges(removed: tuple[int, ...], changed: tuple[int, ...])` and `sibling_changes(session, snapshot, exclude_id) -> SiblingChanges`: which snapshot cards are no longer open (removed) and which are open with a different category (changed). Reads only.
  - `update_card` itself keeps its signature and its single commit.
- `db/repositories/flags.py`: `open_category_ids(session, ids) -> dict[int, int]` (id to category id for the given ids that are flagged and unreviewed); `delete_for_transaction(session, transaction_id) -> int`.
- `services/transactions.py` `_apply_type_change`: on a change to repayment, call `flags.delete_for_transaction` (R3).
- `domain/insights.py`: `history_note()`; `subscription_groups(...)` split out of `subscriptions_recommendations`; `covered_merchants(subscriptions, category_names, other_ids) -> set[str]`; drop `in_fee_category` from `FeeCharge`.
- `domain/recurring.py`: `monthly_charges` spike rule; `find_price_rise` sustained check; helper `_close(a, b)` using `within_band(min, max, SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT)`.
- `services/insights.py`: `InsightsReport.history_note: str`; filter covered price rises; remove dead filters.

## Approach

Fix each item at the lowest layer that owns it, keep services as one unit of work, and add no dependency.

R1: the crash is `FlagReason(flag.code)` in `services/review.py::_items`. Wrap the lookup and `reason_text` in a try for `ValueError`, `KeyError`, `TypeError` (narrow, not bare `Exception`); on failure skip the reason and warn. A card whose only flag is unknown shows with no chips; it still counts, which is honest (it is flagged).

R2/R4 (one mechanism). The route snapshots the page before the save (`review.page_snapshot`), runs `update_card`, then asks `review.sibling_changes` what else moved. From that it builds the out-of-band pieces and `list_state`: cards left on the page = `len(snapshot.ids) - 1 - len(removed)`; if above zero the state is "" else "empty" when `remaining == 0` else "reload". This replaces the arithmetic in `_list_state`, which wrongly counted only the saved card. The pager div is blanked in the two states where it would be stale. `reload_url` is `_page_url(page_number)`; the server clamps a page that no longer exists.

R3: `_apply_type_change` already owns the category consequences of a type change; deleting the transaction's flags there covers edit and revert. `flag_batch` and the queries already flag only purchases and refunds, so nothing re-adds them.

I1: delete the field end to end; the SQL no longer selects `category_id`; `_fees_category_id` stays because it still widens the match.

I2: `history_note()` returns `f"Import at least {INSIGHTS_MIN_MONTHS} months of statements for recommendations"`; `InsightsReport` carries it. Build must search the templates (and the dashboard) for other copies of the literal and route them through the same value.

I3: a template-only caption, taken from `report.month`. The savings are not recomputed.

I4: investigation first. `_fees_item` already returns key `fees`, `dismiss()` already names it "Fees and interest", and `test_insights_dismiss_routes.py` already posts `kind=fees, key=fees`. So the work is a regression test and a recorded finding, not a code change, unless the new test fails.

S1: `subscriptions_recommendations` is split so the call-out groups and new-note subscriptions come from one function, `subscription_groups`; `covered_merchants` returns those merchants. `_subscription_items` builds price-rise recommendations only for merchants not covered. The `price_rises` card lines and `rise_percent` still use every rise. Dismissal is unaffected: dismissed rises are dropped before anything is built, and the price-rise card has no dismiss control, so the entry's only dismiss path is the list entry that is now left out when covered; accepted, see Risks.

S2: both rules live in `domain/recurring.py` so `find_subscription` and `find_price_rise` share them through `monthly_charges`. Ties and band maths stay integer-only (`within_band`).

S3: delete the two membership tests; mypy and the existing tests prove nothing else changes.

## Slices

1. Review resilience (R1, R3): `_items` skip, `flags.delete_for_transaction`, `_apply_type_change`. Tests first (unit).
2. Review sibling cards and pager (R2, R4): repository helper, `page_snapshot`, `sibling_changes`, route rewrite of `_list_state` and the context, `_reviewed.html`, `_card.html` `oob`, `index.html` pager wrapper. Integration tests with two same-merchant cards, then the reload state.
3. R5: Jinja comment in `macros/nav.html` (both badge macros).
4. Insights tidy (I1 to I4): remove `in_fee_category`; `history_note`; caption and panel text; fees dismiss round-trip test.
5. Subscriptions (S2, S3): spike rules in `domain/recurring.py` with unit tests; remove dead filters in `services/insights.py`.
6. Double count (S1): `subscription_groups`, `covered_merchants`, service filter, total-equals-sum tests.
7. `factory/validate all`; run AT-054 to AT-072 and confirm no acceptance file changed (`git diff --stat tests/acceptance` empty).

## Test Plan

Unit (`tests/unit/`)
- `test_review_service.py`: R1 a `Flag` row with code `legacy_code` next to a valid one gives a card with the valid reason only, and params missing a key does not raise; `review_card` likewise. R2 `page_snapshot` and `sibling_changes` with two same-merchant uncategorised cards where "Always categorise" on one clears the other (removed) and where the sibling has a second flag (changed, still open). R3 save an edit to repayment (service-level through `transactions.save_edit`, or in `test_transaction_edit_service.py`) leaves zero `Flag` rows for it and `unreviewed_count` drops; revert-to-repayment likewise.
- `test_recurring.py`: S2 month with a regular charge and a larger one-off gives the regular charge; a spike that falls back (16.99 x5, 40, 17.50) gives no price rise from the spike month; a genuine earlier rise masked by a later spike (16.99, 18.99 x3, 60, 18.99) still reports the earlier rise; the PRD Netflix case (six at 16.99, then 18.99) still reports $2.00; `find_subscription` cost is the regular charge when a one-off shares its month. Update any existing `monthly_charges` test that encodes "largest wins" for an out-of-band pair; that test encodes the bug.
- `test_insights_domain.py`: I1 `FeeCharge` built without the field; I2 `history_note()` for the shipped value and with `INSIGHTS_MIN_MONTHS` monkeypatched in the module; S1 `covered_merchants` for a call-out category, a new note inside a call-out (not double listed) and a lone ordinary subscription (not covered); `FEES_KEY == "fees"`.
- `test_insights_service.py`: S1 a merchant with a price rise and a category call-out; a merchant with a price rise that is also a new subscription; each asserts `report.total_saving_minor == sum(item.recommendation.saving_minor or 0 for item in report.items)` and that `report.price_rises` still lists the rise. S3 the existing tests pass unchanged. I4 dismiss fees, restore.

Integration (`tests/integration/`)
- `test_review_routes.py`: R1 insert an unknown-code flag directly, `GET /review` is 200 and shows the card. R2 two cards, same merchant, HTMX "Always categorise" on one: response contains `hx-swap-oob="delete"` for the other card id, the `review-changed` trigger count equals the database, a second POST to the removed id is 404. R2b sibling with another flag is re-rendered with the new category. R4 reload state: more than 50 cards, answer for the last card on page 1 blanks `review-pager` and the Reload link is `/review`; on page 2 it is `/review?page=2`; non-HTMX post still 303. R3 edit through the transactions route to repayment, `/review` and the badge no longer list it.
- `test_insights_routes.py`: I2 text matches; I3 each `recommendation-saving` caption and the total sub-line include "12 months to November 2026"; the saving text itself is unchanged.
- `test_insights_dismiss_routes.py`: I4 fees dismiss and restore round trip (add only if the existing tests do not already assert gone-then-back).
- `test_review_browser.py` (existing marker `browser`): with two same-merchant cards, "Always categorise" on one makes the other disappear without a reload; skip if the existing browser harness does not already drive the Review page.

Acceptance: no edits; run `tests/acceptance/test_f05_anomalies.py`, `test_f06_dashboard.py`, `test_f07_insights.py` (AT-054 to AT-072) unchanged. `test_f07_recommendations_are_ranked_by_annual_saving_with_a_total` is the guard for S1.

Static: `factory/validate lint`, `typecheck` (strict; the removed fields must leave no references), `build`, `test`, `screens`, then `all`.

## Risks

- S1 removes a price-rise entry from the list when its merchant is in a call-out or new note, so that entry's "Not relevant" button is not shown. Dismissing the call-out's subscription (new notes) or leaving the rise on the Price rises card are the remaining paths. The alternative (netting the rise out of the call-out saving) makes the shown saving disagree with the title's annual cost. If QA prefers it, only `_subscription_items` changes.
- S2's "smallest charge in a month" rule changes `monthly_charges` for out-of-band pairs. A merchant genuinely billed two different plans in one month would show the cheaper one. Rare, and consistent with the PRD's "roughly monthly" subscription idea; the PRD cadence ruling itself stays out of scope.
- S2 cannot tell a real one-month rise from a spike in the selected month when only one charge exists; the PRD Netflix example requires reporting it, so that is kept.
- R2 uses the `delete` out-of-band swap. The vendored htmx must support it (`hx-swap-oob="delete"`, htmx 1.9 and 2.x). Build checks the vendored version; if absent, fall back to `outerHTML` swaps of an empty element with the same id.
- I2 and I3 edit visible text. Existing tests that assert "estimated saving" or the history literal (search `tests/` and `tests/support/site.py`) may need matching only if they match the caption exactly; the AT text for the history note must not change.
- Sibling snapshot reads at most 50 ids plus their categories, so cost is negligible; the performance tests (`test_flag_performance.py`) should not move.
- The agent has no search tool in this session, so references to `in_fee_category`, the history literal and "estimated saving" in tests and templates were not enumerated; Build must search for them before deleting or changing.

## Decisions

- Skip an unknown flag reason rather than show generic text — a code we cannot word has no honest chip, and the card stays reviewable through its other reasons.
- Detect stale sibling cards by snapshotting the page before the save and diffing after, then delete or refresh them out of band — it covers learned keyword rules that move other merchants, not only the same merchant, with two cheap reads.
- Blank the pager out of band in the reload and empty states and point Reload at the current page — the range text and links are wrong once cards have left, and page 1 is the wrong landing place from page 3.
- Remove flags in `_apply_type_change` when a transaction becomes a repayment — it is the one place that already handles type-change consequences for both edit and revert.
- Keep `text-[10px]` on the Review badge — no token is below 12 px and 12 px overflows the 16 px badge; comment says so.
- Delete `in_fee_category` rather than use it — nothing needs it, and the fees query already matches on category or keyword.
- Derive the history note from `INSIGHTS_MIN_MONTHS` in the domain and carry it on the report — one source for every page that shows it.
- Label savings with "12 months to <selected month>" as caption text only — it states the period without changing amounts or test ids.
- Treat the fees key as already stable (`fees`) and add a regression test rather than new code — dismissal already works end to end.
- Drop a covered price-rise recommendation from the ranked list (it stays in the Price rises card) — the call-out or new note already counts that merchant's full annual cost, and this keeps total equal to the sum listed without touching AT text.
- Define a one-off spike as a larger same-month charge outside the tolerance band, or a higher charge the selected month has fallen back from — both testable with integer maths, and neither alters the PRD Netflix example.
- Remove the `category_id in categories` filters in `services/insights.py` as the dead ones — the foreign key guarantees the category exists.
