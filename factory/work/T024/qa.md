# QA Review: T024 "Not relevant" and the dashboard's top three

Run: RUN-2026-12-21-T024-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test 2001 passed and 12 skipped as pending F10, screens 19 passed). No blocking issues. Three non-blocking items below.

## Acceptance Criteria Review

- AT-071 enabled by deleting the skip decorator only: met. The diff of `tests/acceptance/test_f07_insights.py` removes only the decorator and the then-unused `import pytest`; assertions are unchanged. `Site.dismiss_subscription` is implemented, and the test passes. `factory/backlog/acceptance.toml` is updated.
- Storage, revision `0010`: met. `dismissed_recommendation` has `id`, `kind`, `key`, `amount_minor` and a unique constraint on `kind` + `key`. It matches the ORM model, and `downgrade` drops the table. The Alembic comparison test passes within the full run.
- Button on every recommendation article and subscription row, hiding the entry everywhere: met, with the aggregate exception (see Issues, spec question). `_recommendation.html` and `_recurring.html` use the `dismiss_form` macro with `data-testid="dismiss-recommendation"`. A subscription is dropped before recommendations are built, so the rows, the totals, the audit and the call-outs all exclude it. A price rise is dropped before its rows and article are built. Other kinds are filtered after ranking, and `above_usual` follows the surviving creep items. The total is computed from the survivors.
- Keys and stored amounts: met. Subscriptions use the merchant and `monthly_minor`. Price rise uses the merchant and `increase_minor * 12`, which is the recommendation saving. Small purchases and risers use the merchant. Creep uses the category id. Fees uses `fees`. The `new:` note dismisses its merchant as kind `subscriptions`.
- Hidden while the amount is equal, in any month, back when it differs by any amount: met. The check is exact equality with no month in the key. The tests cover a +1 and a -1 change and a later month. The same merchant under two kinds is independent, because the unique key includes `kind`.
- Undo: met. `POST /insights/dismiss/undo` deletes the row, is a no-op when it is already gone, and re-renders `#insights-content`. The toast carries an Undo form with `data-toast-undo`.
- Dashboard card: met. It shows the top 3 with a saving, each with `dashboard-recommendation` and a `/year` saving. The link goes to `/insights?month=`. It shows the empty line with no link when there is nothing, and it is absent with no transactions. Tests cover each state.
- Dashboard polish: met.
  - Share uses the positive-spend denominator, the same as the doughnut. A test shows the positive rows summing to 100% within rounding.
  - A change that rounds to 0.0% has `percent_tenths` None, so no chip, and the amount is kept.
  - `phone_list_shown` replaces the literal 5 in the row classes, the checks and the label. The one `_transactions.html` `> 4` is a different constant, noted in the build record and out of scope.
- Performance: met. The 20,000-row test now seeds a recurring merchant with a price rise, asserts the card renders, and stays under the 1.0 s budget.
- Mockup comparison, 1440 px (`factory/screens/dashboard.png` against `factory/design/screens/dashboard.png`): the Recommendations card sits after the Transactions card and uses the Insights panel look (amber-soft rows, trend icon, ghost accent link, tabular savings). The rest of the page matches the mockup's layout. The differing numbers come from the existing screens seed, not this task. No clear mismatch. I did not open the 390 px screenshot separately. The card uses the same classes with `max-md` variants, and `validate screens` passed.
- Routes need login and CSRF, and an unknown kind or key is a 404: met, with integration tests for each (login redirect, 403 without a token, 404 for a bad kind or key on both routes).
- `factory/validate all` passes: met, reproduced.

## Correctness Pass Findings

1. `routes/insights.py` re-renders with `suggest=False` after an HTMX dismiss or undo, so the suggested-budgets form is lost. Confirmed as real but minor. The Plan's Risks section already accepted it, because the suggest form and the dismiss buttons are in different regions. It is a Low, non-blocking issue.
2. `dashboard/index.html`, `data-less="Show top {{ phone_list_shown }}"aria-expanded="false"`, has no space between the attributes. Confirmed in the diff, introduced by this task. Browsers recover from the parse error and read `aria-expanded` as its own attribute, so behaviour is unchanged. It is a Low, non-blocking issue, and a one-character fix.
3. In `services/insights.py`, the risers `skip` set is built from the creep categories before dismissals apply. Rejected as a defect. If a creep category is dismissed, its merchants staying out of Biggest risers matches the intent (one topic is not re-surfaced as another) and keeps Undo consistent. The task says nothing to the contrary. If it should change, it is a spec question for a later task.

## Issues

Blocking: none.

Non-blocking:

1. Low. A dismiss or undo drops an open "Suggest budgets" form and any unsaved edits, because the whole body is re-rendered with `suggest` off. It does not block because the plan accepted it, and it is not normal use of the dismiss buttons.
2. Low. The missing space between `data-less="..."` and `aria-expanded` in `dashboard/index.html` (around line 118). It does not block because browsers parse it correctly.
3. Low, spec question. The audit and per-category call-out entries have no "Not relevant" button, and the fees key is `fees`. The PRD says "The user can dismiss a recommendation ... a dismissed subscription or merchant isn't recommended again unless its amount changes." The PRD example and AT-071 dismiss a single subscription. Aggregates have no single merchant or amount key, and their members can be dismissed from the subscription rows, which also updates the audit and call-out wording. Fees is a single recommendation. I accept this reading and recorded the resolution in the decision log. It does not block.
4. Low. The aggregate call-out carries a saving and counts in the total potential saving, but cannot be dismissed on its own. This follows from item 3, so it is part of the same spec question.

## Test Coverage Review

- Unit service tests (`test_insights_dismissals_service.py`) cover:
  - the hidden-while-unchanged rule across months;
  - a +1 or -1 change reinstating an entry, for subscriptions and for a saving;
  - independence by kind, Undo and the idempotent re-dismiss;
  - creep removing the Above your usual entry;
  - the fees key;
  - unknown kind and key errors;
  - `top_recommendations` (at most three, in saving order, equal to the first savings of the page, skipping dismissed entries, and excluding no-saving entries).
- `test_dismissals_repository.py` covers upsert, replace, per-kind keys and delete.
- Integration tests cover login, CSRF, 404s, the button on every keyed article and row, the plain 303 post, the HTMX body plus toast with Undo, and the Undo round trip. The dashboard tests cover the card (top three, order, link, empty state, absent with no data), the share, the 0.0% chip and the constant.
- The reports unit tests add the positive-share and 0.0% cases. The existing share assertion was changed to the new denominator, which the task asked for. It is a unit test, not an active acceptance assertion.
- AT-071 is the acceptance proof and it passes.
- No acceptance test defines its own stand-in. The only acceptance change is the decorator removal. The new tests use the shared `Site` and `builders`.
- The `.github/workflows` files are untouched.
- Not covered: the optional browser test (HTMX swap, toast fade and CSP console errors) was not added, so the client-side swap and toast behaviour is exercised only through server-rendered fragments. This is not blocking, because the plan marked the test optional.

## Follow-ups

Candidate follow-up task, "Insights dismissal polish":

- Preserve the suggested-budgets form across dismiss and undo, or send `suggest` through the swap.
- Fix the attribute spacing on the Show top toggle.
- Add the browser test for dismiss, toast and Undo with no CSP errors.
- Decide whether the audit and call-out entries should become dismissible as a group.
