# QA Review — T017: Review actions, flag sweep and dashboard callout

Run: RUN-2026-12-21-T017-QA
Base commit: 2077f019bcf990e7235c9c3030c084620dca13a6

## Verdict

Pass With Minor Issues

I re-ran `factory/validate all`: lint, typecheck, build, test (1523 passed, 28 skipped) and screens (17 passed, 2 skipped) all pass. There are no blocking issues. Three non-blocking issues are recorded below.

## Acceptance Criteria Review

- AT-057 and AT-060 enabled by deleting the skip decorators only. Met. The diff of `tests/acceptance/test_f05_anomalies.py` is the two `@pytest.mark.skip` lines. Both tests pass, and `Site.review_update` exists in `tests/support/site.py`.
- `POST /review/{id}` saves category, note and reviewed in one commit. Met. `services/review.py:update_card` validates first, then does one `session.commit()`. A category change or `reviewed` marks the card reviewed. A note-only save re-renders the card.
- Rule offer on the card. Met. `_card.html` has a checked `remember_rule` checkbox and a mono `rule_keyword` input pre-filled with the merchant, and `data-edit-form` hooks it into `syncEditForm`. The browser tests cover it.
- Flag sweep. Met. `flags.clear_resolved_uncategorised` is one DELETE. It runs from `recategorise_matching`, `set_user_category`, `save_edit` and `revert_edit`. Swept rows are not marked reviewed. Unit tests cover the sweep.
- Reviewed removes the card, with an `HX-Trigger` count and a toast with Undo, fading after 8 s. Met. `_reviewed.html` and `app.js` do this, and the browser tests cover it.
- Undo "so the card is back". Partly met; see issue 1. Undo brings the card back after Mark reviewed alone. It does not after a category change.
- A note shows in Transactions and on the dashboard. Met, covered by integration tests.
- 404, login and CSRF behaviour, and 303 for plain posts. Met. Both routes map `TransactionNotFoundError` to 404, and the integration tests cover login, CSRF and the plain redirect.
- Dashboard callout, singular and plural, hidden at 0. Met, with integration tests.
- `htmx:responseError` 404 toast, with no inline script and no `style=`. Met. The browser tests fail on console and CSP errors.
- `factory/validate all` passes. Met, reproduced.
- Mockup comparison. I did not re-read the screenshots. The Build record states it compared `review.png`, and the screens run passes.

## Correctness Pass Findings

1. Undo after a category change does not bring the card back. **Confirmed, non-blocking spec question.** `set_user_category` sweeps the card's own flag, and `undo_reviewed` only clears `reviewed`. The card needs a flag row to be listed, so it stays gone. The toast says "Marked reviewed" with Undo, so Undo looks like it did nothing for this path. The plan contradicts itself here: the sweep removes the flag, yet Undo should bring the card back. The PRD has no Review Undo, and Build recorded its choice as a decision. Recorded in the decision log (QA) and as issue 1.
2. `_list_state` assumes one card left the page. **Confirmed, non-blocking.** With "Always categorise" on a card whose merchant has other cards on the page, the other cards lose their flag but stay on screen. `_list_state` returns "" because `on_page > 1`. If every remaining card was swept, the badge goes to 0 and no empty panel shows. Acting on a stale card gives a 404 and the "That item no longer exists. Reload the page." toast. Build documented this limitation, and the data is correct and recovers on reload. Issue 2.
3. `update_card` sets the note before steps that can raise. **Rejected.** Every `SpendTrackerError` source (unknown category, keyword length) is checked before the note is assigned. `learn_rule` and `recategorise_matching` raise nothing in this path.
4. `undo_reviewed` accepts any reviewed transaction. **Confirmed, non-blocking nit.** Clearing `reviewed` on an unflagged row has no visible effect. Issue 3.
5. Pagination nav stays stale in the "reload" state. **Confirmed, nit.** The "Reload the page" note covers it. Folded into issue 2.
6. Whether htmx swaps the 400 responses. **Verified fine.** `base.html` sets the `htmx-config` `responseHandling` with `{"code": "400", "swap": true}`, so the re-rendered card with its error is swapped.

## Issues

1. **Non-blocking, Medium: Undo toast is misleading after a category change.** Reason it doesn't block: the category and rule are intentionally kept, the plan is self-contradictory on this path, and no acceptance criterion or PRD text requires the card to return. Suggest hiding Undo or changing the toast wording in this case, or restoring the flag on Undo. Logged in the decision log.
2. **Non-blocking, Medium: sibling cards swept by a new rule stay visible and stale.** Reason it doesn't block: the data is correct, the badge is right, the failure is graceful (a 404 toast), and Build documented it. The fix would be to return an OOB removal of the swept card ids, or to reload the list when `moved > 0`.
3. **Non-blocking, Low: `undo_reviewed` doesn't check for a flag.** Reason it doesn't block: it has no visible effect on unflagged rows.

## Test Coverage Review

- Each criterion has a test that would fail without the change: unit tests for the sweep (including `none` rows untouched) and for `update_card`/`undo_reviewed`, integration tests for both routes and the dashboard callout, five browser tests, and AT-057 and AT-060.
- The new acceptance tests use `Site` and the real app. No new subclass or stand-in of an internal interface was added, so D-044 is satisfied.
- Earlier-contract check: the only earlier test edited is `test_settings.py::test_other_saved_values_show_no_message`. It is an integration test, not an acceptance test. The change was narrowed to `'role="status" class='` because `#toasts` now always carries `role="status"`. The test still checks that the alert is absent, so it is not weakened. The dashboard "no callout" test was made Budgets-only, with callout tests added.
- Gap: nothing tests two cards of the same merchant on one page with "Always categorise" (the issue 2 scenario).
- `.github/workflows/` is unchanged.

## Follow-ups

Candidate task: Review card polish after bulk teaching. (a) After a rule moves other cards, remove or refresh those cards, and show the empty state when none remain. (b) Make Undo and its toast consistent after a category change. (c) Make `undo_reviewed` require a flag, or document why it doesn't. (d) Refresh the pagination nav in the "reload" state.
