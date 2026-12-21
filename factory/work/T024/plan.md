# Task Plan — T024: "Not relevant" and the dashboard's top three

Task: T024
Run: RUN-2026-12-21-T024-PLAN
Date: 2026-12-21

## Goal

The user can press "Not relevant" on a recommendation or a subscription row on Insights. The entry then stays hidden, on both Insights and the dashboard, until its amount changes, and Undo in a toast restores it. The dashboard gains a card with the top three recommendations by saving and a link to Insights, and the leftover M1 dashboard polish is finished.

## Acceptance Criteria

- AT-071 (`tests/acceptance/test_f07_insights.py::test_f07_dismissed_subscription_returns_only_when_its_price_changes`) is enabled by deleting its skip decorator only, and passes. `Site.dismiss_subscription` is implemented to drive it.
- Storage: revision `0010` creates `dismissed_recommendation` (`id`, `kind`, `key`, `amount_minor`, unique on `kind` + `key`). It downgrades cleanly and the Alembic vs model comparison test passes.
- Every recommendation article (title, saving) on Insights has a `Not relevant` button (`data-testid="dismiss-recommendation"`), except the two aggregate subscription entries (audit, category call-out), which have no single key; each subscription row has one too. Pressing it hides the entry everywhere on the page: the ranked list, the Above your usual card (creep), the Price rises card, the Recurring payments rows, the subscription totals, the audit and call-out wording, and the total potential saving.
- Keys and stored amounts:

  | kind | key | stored amount |
  |---|---|---|
  | `subscriptions` (row, or a "new this quarter" note) | merchant | the subscription's `monthly_minor` |
  | `price_rise` | merchant | recommendation saving |
  | `small_purchases` | merchant | recommendation saving |
  | `risers` | merchant | recommendation saving |
  | `creep` | category id | recommendation saving |
  | `fees` | `fees` (the single fees-and-interest recommendation) | recommendation saving |

- A dismissed entry stays hidden while the current amount equals the stored one, in any month (dismissals are not per month). It returns when the amount differs by any amount, up or down (1 minor unit is enough). The same merchant dismissed under two kinds is two independent dismissals.
- Undo (a button in the toast) deletes the dismissal, and the entry returns at once.
- Dashboard: a "Recommendations" card shows the top 3 undismissed recommendations by saving (title, `/year` saving), each `data-testid="dashboard-recommendation"`, and a `See all recommendations` link to `/insights?month=<selected>`. With none (no data, under three months of history and no fee or subscription rules firing, or all dismissed) the card shows the one-line empty state "No recommendations for this month." and no link. It is not shown at all when the account has no transactions.
- Dashboard polish:
  - The category table's Share is the category's share of positive spend, where the denominator is the sum of the positive category spends, the same as the doughnut. A month with a negative category total therefore sums to 100.0% over its positive rows.
  - A change whose percentage rounds to `0.0%` shows no chip (the amount is still shown).
  - The dashboard templates use `PHONE_LIST_SHOWN` instead of the literal 5, including the button labels "Show top 5" and the `loop.index > 5` checks.
- The dashboard still answers in under a second with 20,000 transactions, and `tests/integration/test_dashboard_performance.py` now runs the recommendation computation (with data that makes it do real work).
- The dashboard matches `factory/design/screens/dashboard.png` at 1440 px and 390 px, with the new card styled as the Insights recommendation panel. The mockup has no recommendations card, so it goes after the Transactions card, in the template's reserved M2 slot.
- Every new route needs login and a CSRF token; an unknown kind or key is a 404.
- `factory/validate all` passes.

## Design

### UI

- **Insights recommendation article** (`insights/_recommendation.html`): add a small `Not relevant` ghost button, aligned with the saving column (below it on a phone, 44 px touch target). It is a form that posts to `/insights/dismiss` with hidden `csrf_token`, `kind`, `key`, `month`. The form has `hx-post`, `hx-target="#insights-content"`, `hx-swap="outerHTML"`, `hx-disabled-elt="this"`, and works as a plain post without JS (303 back to `/insights?month=`). Hide the button when the item is an aggregate subscription entry (`kind == "subscriptions"` and the key is `audit` or starts with `category:`). `new:<merchant>` notes show it, and it dismisses the merchant.
- **Subscription row** (`insights/_recurring.html`): the same form (kind `subscriptions`, key the merchant) with `data-testid="dismiss-recommendation"`. Desktop: a seventh narrow column or a right-aligned ghost link under the per-year amount. Phone: under the amounts. Add it to the grid-column string and the header and totals rows so they stay aligned.
- **Price rises card** (`insights/_price_rises.html`): no extra button (the price rise recommendation article carries it). Rows of dismissed price rises are filtered out by the service.
- **Toast**: `insights/_dismissed_toast.html`, the same pattern as `review/_reviewed_toast.html`, appended out of band to `#toasts`. It reads "Marked not relevant" plus the entry's name, with an Undo form (`POST /insights/dismiss/undo`, `hx-target="#insights-content"`, `hx-swap="outerHTML"`, `data-toast-undo`). The existing `app.js` toast code fades it after 8 s and stops the timer on Undo. No new JS. A toast shown by Undo itself is not needed: the restored entry reappearing is the feedback.
- **Insights page body** is split into `insights/_content.html` (everything inside `{% block content %}` after the header, wrapped in `<div id="insights-content">`), included by `index.html`, so HTMX can swap the whole body once: the total, the list, the cards and the subscription totals all change on a dismissal.
- **Dashboard card** (`dashboard/_recommendations.html`, included after the Transactions section): same `panel` classes. The head has the title "Recommendations" on the left and the "See all recommendations →" ghost link on the right (`btn btn-ghost`, accent text, 44 px on phones). Rows are compact (a recommendation title with its `insight_text` filled in, and `{{ saving | compact_money }}/year` right-aligned on desktop and under the title on a phone). They are not expandable and have no dismiss button. Item testid `dashboard-recommendation`, with `data-kind`. The saving lives in a child `data-testid="dashboard-recommendation-saving"`. Empty: `<p data-testid="dashboard-recommendations-empty">No recommendations for this month.</p>`. No hex colours; amber-soft accents only as the Insights panel uses.
- **Polish**: expose `PHONE_LIST_SHOWN` as a Jinja global in `web/templating.py` (`templates.env.globals["phone_list_shown"]`) and use it in `dashboard/index.html` in the row-hiding classes and in the toggle labels and the `> N` checks. `delta_stat` and `delta_inline` already render nothing when `change.percent_tenths is none`, so the 0.0% fix is in the service.

### HTTP routes

All in `web/routes/insights.py`, behind the existing auth middleware and the CSRF middleware.

- `POST /insights/dismiss`, form fields `kind`, `key`, `month` (optional). A bad `kind`, or a key matching no current recommendation or subscription, is a 404. HTMX: returns `insights/_content.html` (re-rendered for `month`) and `insights/_dismissed_toast.html` out of band. Non-HTMX: 303 to `/insights?month=<month>` (`/insights` with no month).
- `POST /insights/dismiss/undo`, form fields `kind`, `key`, `month`. A bad `kind` is a 404. Deleting a dismissal that is already gone is a no-op. Responses as above, without the toast.
- `GET /dashboard` gains `recommendations` in the context (from `insights.top_recommendations`). The `?month=` link is built in the dashboard `Links` (`all_recommendations()`).

### Data model

`dismissed_recommendation` (ORM `DismissedRecommendation`, in `db/models.py`):

| column | type |
|---|---|
| `id` | integer primary key |
| `kind` | String(32), not null; an `InsightKind` value |
| `key` | String(255), not null |
| `amount_minor` | Integer, not null |

It has `UniqueConstraint("kind", "key")`, no foreign keys, and no category cascade (a deleted category's creep key becomes unmatched and is harmless). Alembic `0010_create_dismissed_recommendation.py` (`down_revision = "0009"`), hand-reviewed.

## Approach

Dismissals are a small table read once per report, applied inside the one service that builds recommendations, so Insights and the dashboard cannot disagree.

1. **Repository** `db/repositories/dismissals.py`: `all_dismissals(session) -> dict[tuple[str, str], int]`, `upsert(session, kind, key, amount_minor)` and `delete(session, kind, key)`. No commits.
2. **Service** `services/insights.py`:
   - Refactor `insights_for_month` into a private `_build(session, month, *, suggest, dismissed)` where `dismissed` is the dismissal map (empty to ignore them). Public `insights_for_month(session, month, *, suggest=False)` loads the map and calls it.
   - `_subscription_items`: after `find_subscription` drop any subscription whose `("subscriptions", merchant)` stored amount equals `sub.monthly_minor`, before building recommendations and lines, so the audit, call-outs, new notes, rows and totals all exclude it. A price rise whose `("price_rise", merchant)` amount equals `rise.increase_minor * 12` is dropped from `rises` before building. The `rise_percent` badge on rows then comes from the undismissed rises.
   - After ranking: drop items whose `(kind, key)` entry has a stored amount equal to `recommendation.saving_minor` (all kinds other than subscriptions), and filter `above_usual` to the surviving creep categories. Totals and `has_saving` are computed from the surviving items.
   - `top_recommendations(session, month, limit=DASHBOARD_RECOMMENDATIONS_SHOWN) -> list[InsightItem]`: shares the ranked-items part of `_build` (fees, history, subscriptions, dismissal filtering) but skips the budget lines and suggestions, and returns the first `limit` items that have a saving. It resolves the month the same way (an empty account gives `[]`). The 0 savings or none-saving audit entry never appears in the top three, since it has no saving. The shared helper is `_ranked_items(session, selected, first_month, dismissed)`.
   - `dismiss(session, kind, key, month) -> DismissedEntry` (name and amount for the toast): builds with `dismissed={}`, finds the target (a `SubscriptionLine` by merchant for kind `subscriptions`, or an item by `(kind, key)` with a saving otherwise), upserts, commits once, and raises `RecommendationNotFoundError` (new, in `domain/errors.py`, message "That recommendation no longer exists") when nothing matches. A known kind with an unknown key gets the same error. `undismiss(session, kind, key)` validates the kind (`InvalidKind` also raises the same error), deletes and commits. The route maps both to 404.
   - The service logs counts and ids only (never merchant names), as the module does.
3. **Dashboard polish** in `services/reports.py`:
   - `share_tenths`: compute `positive_total = sum(cell.spend for ... if cell.spend > 0)` over the month's categories and use `percent_tenths(cell.spend, positive_total)` for positive rows. The month's `total_minor` (the stat card and doughnut centre) is unchanged.
   - `_change`: `percent_tenths` is None when the computed tenths is 0, as well as when the amount is 0 or the baseline is not positive.
4. **Constants**: `DASHBOARD_RECOMMENDATIONS_SHOWN = 3` in `domain/thresholds.py` with the PRD name in a comment ("top three recommendations").
5. **Driver** `tests/support/site.py`: `dismiss_subscription(merchant, month)` loads `/insights` (with `?month=`), finds the `subscription-row` element whose `subscription-merchant` text matches the merchant (case-insensitive prefix match, as the other drivers do), reads `csrf_token`, `kind`, `key`, `month` from the form inside it, posts to `/insights/dismiss` following redirects, and returns the visible text. It asserts a 200.

## Slices

1. Model, migration `0010` and the repository (+ unit tests of the repository against the `db_session` fixture; model comparison test passes).
2. Domain constant and `RecommendationNotFoundError`; service refactor to `_build` with the dismissal filter (subscriptions before recommendation building; price rises; other items and `above_usual` after) (+ unit tests).
3. `dismiss`, `undismiss`, `top_recommendations` (+ unit tests, including Undo and independence by kind).
4. Insights routes and templates: split `_content.html`, dismiss buttons on articles and rows, the toast, and the two POST routes (+ integration tests).
5. Driver `Site.dismiss_subscription`; delete the AT-071 skip decorator only.
6. Dashboard card, route context, `Links.all_recommendations`, Jinja global and the `PHONE_LIST_SHOWN` swap (+ integration tests).
7. Dashboard polish in `reports.py` (share of positive spend; hide 0.0% chip) (+ unit tests).
8. Performance test extended with the recommendation computation; screens test for the dashboard seeded with recommendations. Then run `factory/validate all`.

## Test Plan

- **Acceptance**: AT-071 (criterion 1). `tests/acceptance/test_f07_insights.py` is edited only by deleting the one `@pytest.mark.skip(reason=PENDING_RANKING)` line above it. If that constant is then unused in the file, leave it for the remaining pending tests to use or remove only the import-side lint fallout; never edit assertions.
- **Unit** (`tests/unit/test_insights_dismissals_service.py`, `tests/unit/test_dismissals_repository.py`, uses `db_session` and `builders`):
  - dismissed with an unchanged amount stays hidden, in another month too;
  - the amount changing by +1 or -1 minor unit reinstates it (subscription monthly; a saving for a non-subscription kind);
  - the same merchant dismissed as `subscriptions` and as `price_rise` are independent (dismissing one leaves the other showing);
  - Undo restores the entry and the totals;
  - a dismissed subscription is gone from the rows, the audit title and the `/month` and `/year` totals; the total potential saving drops by exactly its saving;
  - dismissing a creep category also removes its Above your usual entry;
  - `dismiss` of an unknown key, or an unknown kind, raises `RecommendationNotFoundError`; a repeat dismiss is idempotent and updates the amount;
  - `top_recommendations`: three at most, in saving order, none for an empty account, dismissed ones skipped (the fourth takes its place), and it equals the first three savings of `insights_for_month`.
- **Unit** (`tests/unit/test_reports_service.py`): a month with a negative category total gives shares that sum to 100.0% (within rounding) over the positive rows, so the table and `chart_categories` agree, and the negative row's share is None; a change that rounds to 0.0% has `percent_tenths is None` while its amount is unchanged.
- **Integration** (`tests/integration/test_insights_dismiss_routes.py`, `tests/integration/test_dashboard_recommendations.py`):
  - both POST routes redirect to login when logged out, and refuse a missing CSRF token with 403;
  - an unknown key and an unknown kind are 404 (dismiss and undo with a bad kind);
  - the HTMX dismiss returns the content fragment plus the toast with an Undo form, the non-HTMX post returns 303 to the month;
  - Undo through HTTP restores the article;
  - the dashboard shows exactly three `dashboard-recommendation` entries in descending saving order, with the link `See all recommendations` to `/insights?month=...`; after dismissing all of them it shows the empty line and no link; the card is absent with no transactions;
  - the dashboard category share and the absent 0.0% chip render as above; the templates carry no literal 5 where `PHONE_LIST_SHOWN` is meant (the "Show top 5" label equals the constant).
- **Performance**: extend `tests/integration/test_dashboard_performance.py` so the data triggers the recommendation work (at least three months of history with the 20,000 rows already seeded, and a recurring merchant), keeping the 1.0 s budget.
- **Migration**: the existing Alembic upgrade and model comparison test, which now covers `0010`.
- **Screens**: `tests/screens/test_screens.py` dashboard renders (desktop and phone) with the seeded design dataset, with the recommendations card visible. Compare against `factory/design/screens/dashboard.png` and `dashboard-phone.png`.
- **Browser** (`@pytest.mark.browser`, optional, one test): press Not relevant, see the toast and the entry vanish, press Undo and see it return, with no CSP console errors.
- `factory/validate all` is the final gate (lint, mypy strict, build, tests, screens).

## Risks

- **Performance**: the dashboard now runs the insights queries. `top_recommendations` skips budgets and suggestions, but the subscription and history queries run over up to about two years of rows. If the extended performance test exceeds the budget, trim by running the history rules only when `enough_history` (already the case) and measure before optimising.
- **Aggregate subscription entries** (audit, category call-out) have no single merchant key, so they carry no button; the user dismisses their members from the subscription rows. This is a reading of "every recommendation" against the task's own key list.
- **Fees key**: the task says "keyword group for fees", but the existing rule produces one fees recommendation (key `fees`). The key stays `fees`. If a later task splits fees by keyword group, only the key changes.
- **Swapping `#insights-content`** drops any open `<details>` in the page and any typed budget suggestions. A refused "Suggest budgets" form is in the same region, but a dismissal happens in a different part of the page than a suggest form, so a re-render with `suggest` off is acceptable.
- Pre-existing tests on the dashboard (the `0.0%` chip, the share values with refunds) may need updating where they asserted the old behaviour; that is a behaviour change the task asks for.

## Decisions

- Aggregate subscription entries (the audit and per-category call-outs) get no Not relevant button; members are dismissed from the rows or the `new:` note — the task defines subscription keys by merchant, and an aggregate has none.
- A dismissed subscription is removed before recommendations are built, so the audit, call-outs, rows and totals all exclude it — the task says it is hidden "everywhere on the page, including the audit and its totals".
- Subscription stores `monthly_minor`; other kinds store the recommendation's `saving_minor`; comparison is exact equality — the task says any change reinstates it.
- Price rise and subscription dismissals are separate kinds, so dismissing one never hides the other — the task requires independence by kind.
- Fees key stays `fees` — the rule builds a single recommendation, so a keyword-group key would add nothing today.
- The `dismiss` route finds the amount server-side from a freshly built unfiltered report rather than trusting a posted amount — a posted value could be forged or stale, and an unknown key gives the required 404.
- HTMX responses re-render a single `#insights-content` region plus an out-of-band toast — one dismissal changes the total, the list, the cards and the totals together, and no new JS is needed.
- The dashboard card goes after the Transactions card, shows only entries with a saving, and has no dismiss button — it is the template's reserved M2 slot, and dismissing is out of scope there.
- `top_recommendations` skips budget lines and suggestions — the dashboard already computes its own budget figures, and this keeps the performance cost down.
- Share uses the sum of positive category spends as the denominator, and the 0.0% chip is suppressed in the service (`percent_tenths` None) rather than in templates — it keeps the rule testable and applies to every card at once.
- `PHONE_LIST_SHOWN` is exposed to templates as a Jinja global — the simplest way to remove the literal without threading it through contexts.
