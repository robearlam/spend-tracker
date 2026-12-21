# Task Plan — T017: Review actions: category, note, reviewed, and the dashboard callout

Task: T017
Run: RUN-2026-12-21-T017-PLAN
Date: 2026-12-21

## Goal

Each card on the Review page becomes actionable: the user can change the category (with the same rule offer as the edit drawer), type a note and press Mark reviewed, and the card leaves the list with an Undo toast and an updated nav badge. Teaching a merchant clears the "couldn't categorise" flag of every transaction its rule now categorises, and the dashboard says how many transactions need review. An app-wide handler turns a 404 from any HTMX action into a "That item no longer exists" toast.

## Acceptance Criteria

- [ ] AT-057 (`test_f05_note_and_reviewed_removes_it_from_the_list`) and AT-060 (`test_f05_teaching_a_merchant_clears_its_flags`) are enabled by deleting their `@pytest.mark.skip` lines only; they pass. `Site.review_update(row, category=, note=, reviewed=, just_this_once=)` is implemented in `tests/support/site.py`.
- [ ] `POST /review/{id}` saves, in one commit: the category (when it differs from the current one, as a user choice, learning a rule unless "just this once"), the note (blank clears it), and marks the transaction reviewed when `reviewed` is sent or the category changed. Without either, the card is re-rendered with the note saved and stays in the list.
- [ ] Changing the category on a card reveals the rule offer: a checked checkbox "Always categorise [editable mono input, pre-filled with the merchant] as **Category**". Unchecking it means Just this once (no rule is created). Unchanged input = merchant rule; edited input = keyword rule (same service semantics as the edit drawer).
- [ ] Teaching clears flags: whenever a transaction's `categorised_by` stops being `none` (user choice, learned rule, `recategorise_matching` from T009/T011/T012, un-repaying a transaction), its `uncategorised` flag row is deleted by one sweep in the service layer. A flag on a row still `none` is left alone. Swept rows are not marked `reviewed`.
- [ ] Reviewed: the card is removed, the nav badges and the "To review" tab count update from an `HX-Trigger` header, and a toast "Marked reviewed" with the description, amount and note appears with Undo. Toasts fade after 8 s. Undo (`POST /review/{id}/undo`) clears `reviewed`, reloads `/review` (`HX-Redirect`) so the card is back and the badge is re-rendered; the category change and any rule stay.
- [ ] A note saved here shows in the Transactions list (`note` testid) and the dashboard transactions card.
- [ ] `POST /review/{id}` for an unknown id, an already-reviewed id, or a transaction with no flag is 404; `POST /review/{id}/undo` for an unknown or not-reviewed id is 404. Both need login (303 to `/login`) and CSRF (403 without). Plain (non-HTMX) posts redirect 303 to `/review`.
- [ ] Dashboard shows `N transactions need review` (singular `1 transaction needs review`) with a link to `/review`, above the stat cards, hidden at 0.
- [ ] `static/js/app.js` handles `htmx:responseError` with status 404 by showing the error toast "That item no longer exists. Reload the page." No inline script, no `style=`, no CSP console errors.
- [ ] Unit tests for the sweep (after user edit, after `recategorise_matching`, `none` rows untouched), integration tests for the routes, a browser test for the rule offer, Reviewed with Undo and the 404 toast.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-057, AT-060.

## Design

### UI

Mockup: `factory/design/screens/review.png` (changed category card with rule offer and typed note; toast with Undo), `dashboard.png` (callout).

- **Card** (`review/_card.html`) keeps its existing header, reason chips and `data-testid`s (`review-card`, `description`, `merchant`, `amount`, `kind`, `category`, `review-reason`). The static category tag is replaced by a `<form>` (class `data-edit-form` so the existing `syncEditForm` in app.js drives the dot, "Was:" line and rule offer):
  - hidden `csrf_token`; row of: category select (`category_select` macro, colour dot), Note input (single line, `name="note"`, label "Note (optional)", placeholder `e.g. new hot water system part`), primary button "Mark reviewed" (`name="reviewed" value="1"`, 36 px desktop / 44 px phone). On phones the three stack.
  - rule offer panel under the row, `data-rule-offer`, hidden until the category differs: accent-soft panel, checkbox `remember_rule` (checked), text "Always categorise", mono text input `rule_keyword` (pre-filled with `item.merchant`, `aria-label="Merchant or keyword to match"`), "as **<Category>**" (`data-offer-category`). A hint line: "Untick for Just this once: only this transaction changes."
  - the form carries `hx-post="/review/{id}"`, `hx-target="closest [data-testid=review-card]"`, `hx-swap="outerHTML"`, `hx-disabled-elt="find button[type=submit]"`; without JS it is a plain POST.
  - ids inside a card must be unique per card: the `category_select` macro gains an optional `field_id` (default = `name`) used for the `id`, the `<label for>` and `hint_line`; cards use `category-{{ item.id }}`, `note-{{ item.id }}`, `keyword-{{ item.id }}`.
  - the card article gets `id="review-card-{{ id }}"` so an OOB swap can find it.
- **Toast region**: `<div id="toasts" role="status" aria-live="polite">` at the top of the content in `frame.html`. A toast is a `data-toast` element: success = green panel with check icon, message, optional Undo button; error = danger-soft. Success toast markup lives in `review/_reviewed_toast.html` (OOB `beforeend:#toasts`). Undo is a small `<form hx-post="/review/{id}/undo" hx-swap="none">` button "Undo" (ghost, accent text, underlined, 44 px target on phone).
- **Reviewed response** (HTMX): empty main body (the card is removed by `outerHTML`), OOB toast, plus, when no cards are left on the page, an OOB replacement of `#review-list` with the empty state ("All caught up") if the total is 0, or a short note "Reload the page for the next payments." with a link to `/review` if more remain on other pages. `index.html` wraps the cards section and the empty state in `<div id="review-list">`.
- **Note-only save** (no reviewed, no category change): the response is the re-rendered card (`outerHTML` swap).
- **Badge/tab count**: response header `HX-Trigger: {"review-changed": {"count": N}}`. app.js listens for `review-changed` on `document.body`: sets the text of every `[data-testid=review-count]` to N, removes them (and resets the "Review, N to review" aria-labels to "Review") at 0, updates `[data-testid=to-review-count]`.
- **Dashboard callout** (`dashboard/index.html`, the M2 slot above the stat cards): amber warning callout (`alert`-style, amber-soft, icon, text "N transactions need review", ghost link "Review them →" to `/review`). Uses the existing `unreviewed_count()` template global; nothing is added to the route. Hidden at 0.
- **404 toast**: built in JS (`textContent`, no innerHTML): error toast "That item no longer exists. Reload the page." appended to `#toasts`.
- Colours only from tokens; no inline `style=`; Esc/focus rules unchanged (no new drawer).

### API contract (HTTP routes)

| Route | Notes |
|---|---|
| `POST /review/{id}` | Form: `csrf_token`, `category_id`, `note`, `reviewed` (`1`), `remember_rule` (`on` or absent), `rule_keyword`, `page` (optional, for the plain redirect). 404 if not an open (flagged, unreviewed) transaction; 400 re-renders the card with the error message (unknown category, keyword too long) for HTMX and the full page otherwise. HTMX: 200 fragment + `HX-Trigger`. Plain: 303 `/review`. |
| `POST /review/{id}/undo` | CSRF. 404 unless the transaction is reviewed and flagged. HTMX: 200 with `HX-Redirect: /review`. Plain: 303 `/review`. |

Both are covered by the existing CSRF middleware (token in form field or `X-CSRF-Token` header from `<body hx-headers>`).

### Data model

No schema change, no migration. Uses `transaction.categorised_by`, `reviewed`, `note` and the `flag` table (delete rows with `code = 'uncategorised'`).

## Approach

Business rules stay in services; the routes parse and render.

1. **Single "user sets a category" function.** Extract the inline block in `services/transactions.py:save_edit` (set `category_id`, `categorised_by = user`, flush, `learn_rule`, `recategorise_matching`) into `rules.set_user_category(session, clock, found, category_id, *, remember_rule, keyword, merchant_before) -> CategoryChange(created, moved)` in `services/rules.py`. `save_edit` and the new review service both call it, so "set category and maybe learn a rule" exists once. The keyword rule stays as today (a keyword equal to the merchant before a rename means "the merchant", i.e. blank). It ends with the flag sweep.
2. **One flag sweep.** New repository function `flags.clear_resolved_uncategorised(session) -> int` in `db/repositories/flags.py`: one `DELETE FROM flag WHERE code='uncategorised' AND transaction_id IN (SELECT id FROM transaction WHERE categorised_by != 'none')`. Service wrapper `review.clear_resolved_flags(session)`. Called from the choke points (flush first, never commit): `rules.set_user_category`, `rules.recategorise_matching` (covers T009 learning, T011 `save_rule_edit`, T012), and at the end of `save_edit` and `revert_edit` after `_apply_type_change` (un-repaying a transaction can set `learned`/`starter`). To avoid an import cycle (`review` imports nothing from `rules`; `rules` must not import `review` if `review` imports `rules`), `rules.py` calls the repository function directly and `review.clear_resolved_flags` is only the public wrapper for other services.
3. **Review service** (`services/review.py`): `open_card(session, id)` (raises `TransactionNotFoundError` unless flagged and unreviewed), `update_card(session, clock, id, *, category_id, note, reviewed, remember_rule, rule_keyword) -> CardResult` and `undo_reviewed(session, id)`. `update_card` validates (known category, keyword length, before changing anything), applies the note (None keeps, blank clears), calls `rules.set_user_category` only when the category differs, sets `reviewed = True` when `reviewed` or the category changed, commits once, and returns the new unreviewed count plus a `ReviewedSummary` (description, amount, note, type) for the toast. A card re-fetch helper `review_item(session, currency, id)` returns one `ReviewItem` (with category choices) for re-rendering. `ReviewItem` gains `category_id`; `ReviewPage` gains `categories: list[CategoryChoice]` (from `categories.category_choices`). Logs carry ids and counts only.
4. **Routes** in `web/routes/review.py` (`POST /review/{id}`, `POST /review/{id}/undo`), mapping `TransactionNotFoundError` to `HTTPException(404)` and `SpendTrackerError` to a 400 card render, as `routes/transactions.py` does. `HX-Trigger` is set with `json.dumps`.
5. **Front end**: reuse `syncEditForm`; add toast auto-dismiss (MutationObserver on `#toasts`, 8 s `setTimeout` per toast, cleared by the Undo click), the `review-changed` handler and the `htmx:responseError` 404 handler to `app.js`. No new libraries.
6. **Why not OOB-render the nav badge**: the badge appears in three variants (sidebar, drawer, phone top bar) and is absent at 0, so decrementing from JS is simpler. 0 to N only happens through Undo, which does a full reload and so is server-rendered.

Files affected: `src/spend_tracker/services/rules.py`, `services/transactions.py`, `services/review.py`, `db/repositories/flags.py`, `web/routes/review.py`, `web/templates/review/_card.html`, `review/index.html`, new `review/_reviewed_toast.html`, `macros/category_select.html`, `frame.html`, `dashboard/index.html`, `web/static/js/app.js`, `tests/support/site.py`, `tests/acceptance/test_f05_anomalies.py` (decorators only), and the new tests listed below. Layer rules hold: routes import services only; the repository is reached through services.

## Slices

1. **Sweep and shared category function.** Add `flags.clear_resolved_uncategorised`; add `rules.set_user_category` and move `save_edit` onto it; call the sweep from `recategorise_matching`, `set_user_category`, and the ends of `save_edit` and `revert_edit`. Add `review.clear_resolved_flags`. Unit tests. Existing T009/T011/T012 tests must stay green.
2. **Review service.** `open_card`, `update_card`, `undo_reviewed`, `review_item`, `ReviewItem.category_id`, category choices on the page. Unit tests.
3. **Routes and card markup.** `category_select` `field_id`, new `_card.html` form, `#review-list` wrapper, `_reviewed_toast.html`, `#toasts` in `frame.html`, the two POST routes with HTMX and plain behaviour. Integration tests.
4. **Front end.** `app.js`: toast fade, `review-changed` badge/tab update, `htmx:responseError` 404 toast; confirm the rule offer works on cards through `syncEditForm`.
5. **Dashboard callout.** Template change; integration tests in `test_dashboard_routes.py`.
6. **Driver and acceptance.** Implement `Site.review_update`, delete the two skip decorators (AT-057, AT-060), leave assertions untouched.
7. **Browser test**, then `factory/validate all` and a look at `factory/screens/review.png` / `dashboard.png` against the mockups.

## Test Plan

- **Unit** (`tests/unit/test_review_service.py`, `tests/unit/test_rules_service.py`, `tests/unit/test_transaction_edit_service.py`):
  - sweep after a user edit via `save_edit` (the edited row's flag goes);
  - sweep after `recategorise_matching` (two other rows of the merchant lose their flag, rows with another merchant keep it), and via `save_rule_edit`;
  - a flagged row whose `categorised_by` is still `none` keeps its flag; a non-`uncategorised` flag code is never deleted;
  - `update_card`: category change marks reviewed and learns a merchant rule; keyword edit makes a keyword rule; just this once creates no rule and moves no other rows; note only keeps it unreviewed; blank note clears; reviewed with unchanged category makes no rule; unknown category and over-long keyword change nothing; unknown, already-reviewed and unflagged ids raise `TransactionNotFoundError`; undo clears `reviewed` and 404s otherwise; swept rows are not marked reviewed.
- **Integration** (`tests/integration/test_review_routes.py` extended): login required and CSRF 403 for both routes; plain post redirects 303 `/review` and the card is gone; HTMX post returns 200 with `HX-Trigger` count, OOB toast and empty body; unknown and already-reviewed id gives 404; Just this once creates no rule (check via `site.rules()`); undo brings the card back and the badge returns; empty-state OOB when the last card is reviewed; note appears on `/transactions`. Dashboard: callout text for 0 (absent), 1 (singular) and 3, with the link. Layout/CSP: the page has no `style=` or inline script.
- **Acceptance**: AT-057 and AT-060 as above, through `Site.review_update`, which reads the card's own form (CSRF token, category option values, pre-filled `rule_keyword`), sends `remember_rule=on` unless `just_this_once`, and `reviewed=1` when asked.
- **Browser** (`tests/integration/test_review_browser.py`, `@pytest.mark.browser`, `live_server`/`page` fixtures, console and CSP errors fail the test): change a card's category and see the rule offer with the merchant pre-filled and the category name; untick and submit (no rule); Mark reviewed removes the card, the badge decrements, the toast shows with Undo; Undo brings the card back; a stale card (deleted in the database or reviewed in another request) shows the 404 toast. Locate by role and text; no `sleep`.
- `factory/validate all`.

## Risks

- **Flag sweep scope**: a global DELETE after every categorising write is cheap (indexed by `transaction_id`, one statement) but must run inside the caller's unit of work and before its single commit. Mitigation: unit tests on each choke point.
- **`save_edit` refactor** changes a heavily tested function; the extraction must be behaviour-preserving, including the rename-then-keyword rule. The existing T012 tests are the safety net.
- **Duplicate element ids** across cards would break labels and the rule offer; handled by `field_id`.
- **Undo after learning**: the rule and the category change stay (only `reviewed` is cleared); the toast says only "Marked reviewed". Matches the task wording.
- **Pagination**: removing a card from page 2 may leave an empty page; the "Reload the page" note covers it.
- The mockup's reason-line extras ("first seen this month", medians) belong to T018/T019 and are not built here.

## Decisions

- Saving a changed category always marks the card reviewed, and the single "Mark reviewed" button submits category, rule choice and note together — the task says saving a category also marks it reviewed and the mockup has one button.
- The `reviewed` form field is optional so the test driver can save a note alone, which keeps the card listed — AT-057 passes `note` and `reviewed=True` together, and note-only is the safe reading of `reviewed=False`.
- Extract `rules.set_user_category` from `save_edit` rather than have review call `save_edit` — `save_edit` needs date/amount/merchant validation the card does not have; one shared function satisfies the "do not re-implement" note.
- The sweep is a global repository DELETE called at the category-writing choke points, not per-route — the task requires it in the service layer; one statement is simpler than tracking touched ids.
- Undo does `HX-Redirect: /review` instead of a fragment swap — it restores the card in its sorted place, the empty state and the badge from 0 with no client-side rendering.
- Badge and tab counts are updated in JS from an `HX-Trigger` payload — the task names `HX-Trigger`; the 0-to-N case is covered by Undo's full reload.
- Dashboard callout reads the existing `unreviewed_count()` template global, singular "1 transaction needs review" — avoids a new route parameter and an extra query per request.
- The rule offer follows the design standard wording (merchant in an editable mono input inside the sentence), keeping the form fields `remember_rule` and `rule_keyword` of the edit drawer — same service semantics, design-standard wording.
- Reviewing a transaction with no flag, or reviewed already, is a 404 — the task requires 404 for unknown and already-reviewed ids; an unflagged row has no card.
