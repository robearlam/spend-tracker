# T024 — "Not relevant" and the dashboard's top three
Epic: E7
Milestone: M2
Depends on: T022, T023
Size: M
Priority: 200
Acceptance tests: AT-071

## Summary

The user can dismiss a recommendation, and a dismissed subscription or merchant stays away until its amount changes. The dashboard shows the top three recommendations with a link to Insights. The dashboard polish left over from M1 is done while the page is open.

Design: `factory/design/screens/dashboard.png`, `insights.png`

## Scope

In scope:
- **Storage:** Alembic revision for `dismissed_recommendation` (kind, key, `amount_minor`; unique on kind and key).
- **Dismiss:** a `Not relevant` button on every recommendation and on each subscription row (HTMX, with the Undo toast pattern from T017). The key is the merchant for subscriptions, price rises, small purchases and risers, the category for creep, and the keyword group for fees. The stored amount is the monthly amount at dismissal for a subscription and the recommendation's saving for the others. A dismissed entry is hidden everywhere on the page, including the subscriptions audit and its totals, and returns when the current amount differs from the stored one (any change: AT-071 brings Spotify back at $14.99, a 7% rise). Dismissals do not depend on the month.
- **Dashboard widget:** the top 3 recommendations by saving (dismissed ones excluded) with their savings and a `See all recommendations` link carrying `?month=`. Hidden with the empty-state line when none. It uses the same service as the Insights page, so the dashboard performance test must still pass; add the recommendation computation to that test.
- **Dashboard polish (T010 follow-up):** the category table's percentage uses the share of positive spend so it matches the doughnut; hide the `0.0%` change chip; use `PHONE_LIST_SHOWN` in the templates instead of a literal 5.
- **Driver:** implement `Site.dismiss_subscription(merchant, month)`; add `data-testid`s `dismiss-recommendation`, `dashboard-recommendation`.

Out of scope: undoing a dismissal from a settings list; per-month dismissals.

## Acceptance Criteria

- [ ] AT-071 is enabled (skip decorator deleted, nothing else changed) and passes.
- [ ] Unit tests: dismissed and unchanged stays hidden; amount changes (up or down by 1 minor unit) reinstates; two dismissals of one merchant under different kinds are independent; pressing Undo restores a dismissed entry.
- [ ] Integration tests: every route needs login and CSRF; dismissing an unknown key is a 404; the dashboard shows exactly three in saving order and none when all are dismissed.
- [ ] The dashboard matches `dashboard.png` including the recommendations card at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

- Percentage label for the doughnut's table: unit-test a month with a negative category total so the table and the doughnut agree.
