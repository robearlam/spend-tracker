# Task Plan — T043: Review is one list that loads as the user scrolls

Task: T043
Run: RUN-2026-12-24-T043-PLAN
Date: 2026-12-24

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The Review page shows the first 50 cards and adds the next 50 below them as the user nears the end, in place of numbered pages. Reviewing or hiding cards before the next load never skips or repeats a card, and never moves the user or loses what they typed.

## Acceptance Criteria <!-- required -->

PRD acceptance tests turned on: **AT-129, AT-130, AT-131, AT-132** (the four tests in `tests/acceptance/test_f05_review_scroll.py`, in file order). AT-054 to AT-060, AT-082 to AT-089 and AT-119 to AT-123 pass unedited.

1. `GET /review` shows at most 50 cards, newest first by each card's newest open `(date, id)`. A group is one card. The page has no `1–50 of N` range, no Previous / Next and no `review-pager`.
2. When more cards follow, the last child of the cards' `<section>` is `#review-more` (`data-testid="review-more"`). It holds the only `rel="next"` on the page: `<a href="/review?page=<N+1>&after=<YYYY-MM-DD>.<id>">`, where the date and id are those of the newest open member of the last card shown. On the last load there is no `#review-more`.
3. With a usable `after`, the response holds the next 50 cards strictly below that position, whatever `page` says, and `page` is only the label the card forms post back (not clamped). Without `after`, or with one that does not parse (`abc`, `2026-13-01.5`, `2026-11-01`, `2026-11-01.`, an id of more than 18 digits), `/review?page=N` behaves as today (clamped offset page).
4. `GET /review` with `HX-Request: true` and `HX-Target: review-more` returns only the fragment: the cards and, if more follow, a new `#review-more`. Logged out, it answers `HX-Redirect: /login` (existing auth gate). The same request without those headers returns the full page.
5. With JavaScript, the next load is requested by itself once `#review-more` is within 600 px below the viewport, also when the list became short through saves. A spinner with `Loading more payments…` shows while it runs.
6. A load that fails (network error, error status, 30 s timeout) shows `Couldn't load more` and a **Try again** button that loads the same address. Nothing retries by itself. After a successful load the text is gone.
7. Without JavaScript the link opens the next 50 cards as a page.
8. Every card (single and group) carries `data-card-key`: the first 16 hex of SHA-256 of its merchant key. After a load, a card whose key is already in the list is removed; the card already on screen, with its typed text, stays.
9. A save or hide compares every open card, not one page: it deletes and re-renders every affected card that is on screen, from any load. Affected cards not yet loaded cause no console error. Scroll position and text typed on other cards are kept.
10. A save or hide answers with the empty state only when nothing is left to review. Otherwise it leaves the list alone (no server reload note). The hidden `reload-note` is shown only when the list holds no card and no `#review-more` while the `To review` count is above 0. Nothing reloads or scrolls by itself.
11. `To review` and the badge count every unreviewed transaction. **Undo** (Marked reviewed and Hidden toasts) reloads the list from the top (unchanged behaviour).
12. Tests cover a group that loses its newest member and is sent again, and a learned rule that changes cards from several loads.
13. The hidden equivalence test covers the `after` read and the whole-list snapshot. `review_items` and `page_snapshot` gain only optional arguments.
14. No CSP or other console errors, no inline script or `style=`; the loading and failure states work at 390 px, light and dark, with tap targets at least 44 px.
15. `CHANGELOG.md` records the change.

## Design <!-- required -->

### Routes (API contract)

`GET /review?page=<n>&after=<YYYY-MM-DD>.<id>`. Both optional. No new routes. The POST routes, their forms and their fields do not change.

- Fragment when `hx-request == "true"` and `hx-target == "review-more"`: `review/_more.html`. Otherwise `review/index.html`.
- Next address: `/review?page={listing.page + 1}&after={date.isoformat()}.{id}`.

### Services, repository (data model: no schema change, no migration)

`services/review.py`:

- `@dataclass(frozen=True, slots=True) class LoadPosition: date: dt.date; transaction_id: int`.
- `review_items(session, currency, page, *, after: LoadPosition | None = None) -> ReviewPage`.
- `ReviewPage` gains `page: int` (the label: `max(page, 1)` with `after`, else the clamped page) and `next_after: LoadPosition | None`. `items`, `pagination`, `total`, `categories` stay.
- Fetch `REVIEW_PAGE_SIZE + 1` keys; `next_after` is set only when the extra one exists, from the last kept card: the `ReviewItem` itself, or `group.items[-1]`.
- `ReviewItem.card_key` and `ReviewGroup.card_key` properties from one helper (`sha256(merchant_key)[:16]`), which `_group_element_id` also uses.
- `page_snapshot(session, page: int | None = None)`. None: every open card, newest first, from one light query. A given page: same result as today.
- `card_changes`: signature unchanged. It reads the light rows of all open cards once (no key filter in SQL, so no parameter limit), works out removed and changed from them, then calls `open_members` only for the saved key and the changed keys.

`db/repositories/flags.py`:

- `open_card_keys(session, limit, offset, before: tuple[dt.date, int] | None = None)`: with `before`, keep ranked rows where `date < d` or (`date == d` and `id < i`).
- New `open_rows(session, keys: list[str] | None = None)` returning a small dataclass `(id, merchant, category_id, date)` for open transactions, oldest first by `(date, id)`, built on `_is_open()` (so `VISIBLE`). No category join.

### UI

`review/index.html`:

- Outer container gets `data-review`.
- `#review-list`: empty state when `listing.total == 0`, else the `<section aria-label="Payments to review">` whose content is `{% include "review/_more.html" %}`.
- After `#review-list` (outside it), when `listing.total > 0`: `<p data-testid="reload-note" data-reload-note [hidden]>Reload the page for the next payments. <a href="/review">Reload</a></p>`, same classes as today's note. `hidden` is left off only when `listing.items` is empty (an `after` address with nothing below it, opened without JavaScript).
- Delete the `#review-pager` block and `page_url` from the context.

`review/_more.html` (new): the loop over `listing.items` (moved from `index.html`, including `card_form`), then, if `next_url`:

```
<div id="review-more" data-testid="review-more" class="flex flex-col items-center gap-3">
  <a href="{{ next_url }}" rel="next" data-load-link
     hx-get="{{ next_url }}" hx-trigger="near-end, click" hx-target="#review-more" hx-swap="outerHTML"
     hx-indicator="#review-more-spinner" hx-request='{"timeout": 30000}'>Load more payments</a>
  <span id="review-more-spinner" role="status">spinner + "Loading more payments…"</span>   (class "hidden [&.htmx-request]:flex")
  <div data-load-error hidden role="alert">
    <p>Couldn't load more</p>
    <button type="button" (same hx-get, hx-target, hx-swap, hx-indicator, hx-request) hx-disabled-elt="this">Try again</button>
  </div>
</div>
```

The link and button use the existing secondary button classes (`btn h-11 min-h-11 ... md:h-9 md:min-h-9`); colours from tokens only. The link text must not contain `Previous`. The `Couldn't load more` text must appear nowhere else on the page.

`_card.html`, `_group.html`: add `data-card-key="{{ item.card_key }}"` to the `<article>`. Nothing else changes.

`_reviewed.html`: remove both `#review-pager` swaps and the `reload` branch; keep the empty swap under `{% if all_done %}`. Update the header comment.

`static/js/app.js` (a "Review: continuous list" block; all of it does nothing without `[data-review]`):

1. **Auto load.** One `IntersectionObserver` with `rootMargin: "0px 0px 600px 0px"`. On `htmx:load` (fires at start-up and for swapped content), observe any `#review-more [data-load-link]` not yet observed (`WeakSet`). On first intersection: `unobserve`, then `htmx.trigger(link, "near-end")`.
2. **Failure.** On `htmx:sendError`, `htmx:responseError`, `htmx:timeout` whose `event.detail.elt` is inside `#review-more`: unhide `[data-load-error]` and hide the link. On `htmx:beforeRequest` from inside it: hide the error again.
3. **Tidy.** A `MutationObserver` (childList, subtree) on `[data-review]`: (a) walk `[data-card-key]` in document order and remove any whose key was already seen; (b) set `[data-reload-note].hidden = !(no [data-card-key] left && no #review-more && Number(to-review-count text) > 0)`. Only write `hidden` when it differs, so the observer does not loop. The count is already current: `HX-Trigger` fires before the swap.
4. **Cards not on screen.** On `htmx:beforeSwap`, if `[data-review]` exists and `event.detail.serverResponse` contains `hx-swap-oob`: parse it into a `<template>`, remove each top-level `[hx-swap-oob]` element whose id starts `review-card-` or `review-group-` and whose target is not in the document (target: the selector after `:` in the attribute value, else `#<id>`), and assign `template.innerHTML` back to `event.detail.serverResponse`.

No CLI change.

## Approach <!-- required -->

Follow ADR-012: the load position is the `(date, id)` of a card, not an offset. Cards leaving the list only move down, so a strictly-below query never skips; the one possible repeat (a group that lost its newest member) is dropped in the browser by `data-card-key`. The server stops tracking what is on screen: it compares every open card after a save and leaves the browser to ignore those it does not show.

Two points differ from the ADR's wording because of how htmx 2.0.11 behaves (see Decisions): `rootMargin` is not a supported `hx-trigger` modifier, and an out-of-band swap with no target logs a console error.

Files affected:

- `src/spend_tracker/db/repositories/flags.py`
- `src/spend_tracker/services/review.py`
- `src/spend_tracker/web/routes/review.py`: `after` parsing (regex `\d{4}-\d{2}-\d{2}\.\d{1,18}` with `date.fromisoformat`; anything else is None), `_next_url(listing)`, the fragment branch, `next_url` in both full-page renders (`review_page` and `_render_card`); `page_snapshot(session)` with no page in the three save routes; delete `_list_state` and `reload_url`, pass `all_done = remaining == 0`. `_page_url` stays for the no-JavaScript redirects.
- `src/spend_tracker/web/templates/review/`: `index.html`, new `_more.html`, `_card.html`, `_group.html`, `_reviewed.html`
- `src/spend_tracker/web/static/js/app.js`
- tests (below), `CHANGELOG.md` (under Unreleased, Changed)

`tests/support/site.py` needs no change: `review_load` exists and the other drivers follow `rel="next"`.

## Slices <!-- required -->

1. Repository and service: `before`, `open_rows`, `LoadPosition`, `ReviewPage.page` / `next_after`, `card_key`, with unit tests. Existing behaviour unchanged.
2. Route and templates: `after`, `_more.html`, `#review-more`, pager removal, `data-card-key`; update the paging integration tests; enable AT-129 and AT-130.
3. Saves over the whole list: `page_snapshot(session)`, light comparison, `_reviewed.html`; update the reload-note integration tests; add the equivalence reads.
4. `app.js`: auto load, failure state, repeats, reload note, off-screen swaps; browser tests; enable AT-131 and AT-132.
5. `CHANGELOG.md`; `factory/validate all`; look at `factory/screens/review*.png`.

## Test Plan <!-- required -->

**Acceptance (delete the `skip` decorator only):** AT-129 (criteria 1, 2, 3), AT-130 (3, 11), AT-131 (5, 8, 9), AT-132 (6). The tests in `test_f05_review_delete.py` stay skipped (T044).

**Unit** (`tests/unit/test_review_service.py`, `test_review_groups.py`):

- `next_after` is None at 50 cards and set at 51; it is the group's newest member when a group is 50th.
- `after` returns the cards strictly below, including the tie on date (lower id); `page` is not clamped with `after` and is clamped without.
- Reviewing cards above the position skips nothing; a group losing its newest member comes back below the position with the same `card_key`.
- `page_snapshot(session)` covers more than 50 cards; `card_changes` reports a removal and a change beyond card 50.

**Integration** (`test_review_routes.py` unless noted):

- The fragment: no `<html`, holds cards and the next `#review-more` (101 cards), none on the last; logged out gives `HX-Redirect`.
- Bad `after` values (the list in criterion 3) behave like no `after`, status 200.
- `#review-more` is the last child of the section, one `rel="next"`, `data-card-key` on single and group cards, no `review-pager` / `range`, no inline style or script.
- An `after` below every card with cards remaining: reload note not hidden, link to `/review`, no empty state.
- A group losing its newest member (49 newer singles, the pair split across the 50th position, one older single) is in the second load again with the same key.
- A keyword rule covering cards in both loads: the response deletes all of them and triggers the right count.
- Updated tests: `test_the_list_pages_at_fifty...` (next address with `after`, no `prev`); the three "reload note" tests in this file (`..._of_a_page_points_at_the_other_pages`, `..._on_page_two_...`, `..._on_page_one_...`) now assert no `review-list` swap, or for the 49-delete case only the deletes and the count; `test_the_twin_going_too...` drops the pager asserts; `test_a_normal_get_still_shows_the_pager...` asserts `#review-more` instead; `..._of_a_page_points_at_the_other_pages` in `test_review_group_routes.py` and `test_review_hide_routes.py` likewise.
- `test_hidden_equivalence.py`: add `review_items(..., after=LoadPosition(date(2026, 11, 20), 10**9))` and `page_snapshot(session)` to `_snapshot` (a date inside the seeded data).

**Browser** (`test_review_browser.py`, each recording console errors and asserting none, except where a load is aborted):

- Auto load adds the 51st card with no console error (7, 14).
- Group resent: hide the group's newest row, scroll, one card for that key remains and its typed note is kept (8, 12).
- Keyword rule that removes both on-screen and not-yet-loaded cards: no console error, no jump (9).
- Removing every loaded card while the load is aborted leaves no reload note while `#review-more` is there; with no `#review-more` and no card and count above 0 the note shows (10). Seed the second state by marking the unloaded card reviewed in the database before the load.
- At 390 px wide and dark colour scheme: a failed load shows `Try again` at least 44 px high (6, 14).

**Screens:** `review`, `review-phone`, `review-empty` render as before (no pager).

## Risks

- A load in flight while a keyword rule reviews cards it is bringing can show a card that is already reviewed; pressing it gives the existing `That item no longer exists. Reload the page.` toast. Rare and harmless, so not handled.
- Without JavaScript, a refused save on a card from an `after` load re-renders offset page N, which may not contain that card after other cards have left. The save forms are out of scope, so this stays.
- Re-serialising the response in `htmx:beforeSwap` affects every Review swap; the existing Review browser tests (toast, Undo, rule offer) must stay green.
- Every save reads the light rows of all open transactions (accepted by ADR-012).

## Decisions

Each is also in the decision log.

- `hx-trigger` is `near-end, click`, with `near-end` fired by an `IntersectionObserver` in `app.js` using a 600 px bottom margin: htmx 2.0.11 rejects `rootMargin` as a syntax error, so ADR-012's literal trigger string cannot work.
- `app.js` drops out-of-band card swaps whose target is not on screen: htmx otherwise logs `htmx:oobErrorNoTarget` with `console.error`.
- A load times out after 30 seconds and shows the failure state: htmx has no timeout by default and ADR-012 names timeouts.
- Loading wording is `Load more payments` (the link) and `Loading more payments…` (the spinner): neither PRD nor design gives it.
- The reload note keeps today's wording, sits outside `#review-list` and links to `/review`: after a continuous list the top is the only sensible place to reload from.
- The existing integration tests that expect the server's reload note or the pager are updated: the PRD names these files and ADR-012 removes the behaviour.
