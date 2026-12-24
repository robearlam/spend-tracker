# Build Record: T043, Review is one list that loads as the user scrolls

Task: T043
Run: RUN-2026-12-24-T043-BUILD
Date: 2026-12-24
Commit: fef833e

## Summary

All five plan slices are done. Review shows 50 cards and adds the next 50 below them as the end comes
near, from an `after=<date>.<id>` position, in place of numbered pages. Saves compare every open card.
`app.js` drops repeated cards, drops out-of-band swaps for cards not on screen, shows the failure
state and shows the reload note.

### The two htmx behaviours carried forward from Plan

Both are confirmed in a real browser (Chromium, the vendored htmx) and pinned by tests in
`tests/integration/test_review_browser.py`:

1. `hx-trigger="intersect once rootMargin:600px, click"`: htmx raises `htmx:syntax:error`. The token it
   reports is the `:` after `rootMargin` (it consumes the word first), not `rootMargin` itself.
   Test: `test_htmx_rejects_a_root_margin_on_an_intersect_trigger`.
2. An out-of-band swap with no target: htmx logs `htmx:oobErrorNoTarget` to the console as an error.
   Test: `test_htmx_logs_an_error_for_an_out_of_band_swap_with_no_target`.

The planned departures from ADR-012 are therefore needed and are implemented as planned.

A browser test also caught a bug during this pass: the first version of the off-screen swap filter used
`:scope >` on a `DocumentFragment`, which matches nothing. It now walks `template.content.children`.

## Files Changed

- `src/spend_tracker/db/repositories/flags.py`: `open_card_keys(before=)`, `OpenRow`, `open_rows`
- `src/spend_tracker/services/review.py`: `LoadPosition`, `ReviewPage.page` and `next_after`, `card_key`,
  `page_snapshot(session, page=None)`, light comparison in `card_changes`
- `src/spend_tracker/web/routes/review.py`: `after` parsing, next address, fragment branch, `all_done`
- `src/spend_tracker/web/templates/review/`: new `_more.html`; `index.html`, `_card.html`, `_group.html`,
  `_reviewed.html`
- `src/spend_tracker/web/static/js/app.js`: "Review: continuous list" block
- `CHANGELOG.md`: Unreleased, Changed
- `factory/backlog/acceptance.toml`: AT-129 to AT-132 enabled
- Tests:
  - `tests/acceptance/test_f05_review_scroll.py`: skip decorators deleted only
  - `tests/unit/test_review_groups.py`: load position and whole-list snapshot
  - `tests/integration/test_review_routes.py`: new load tests; pager, next-address and reload-note
    tests updated
  - `tests/integration/test_review_group_routes.py`, `test_review_hide_routes.py`: reload-note tests
    updated
  - `tests/integration/test_review_browser.py`: auto load, list made short by a save, repeated group,
    rule over unloaded cards, reload note, failure on a dark phone screen, timeout, the two htmx pins
  - `tests/integration/test_hidden_equivalence.py`: the `after` read and the whole-list snapshot

## Validation Evidence

In order:

| Command | Result |
|---|---|
| `factory/validate test` (before the old integration tests were updated) | FAIL: 2708 passed, 8 failed (all pager or reload-note expectations the plan lists), 28 skipped |
| `factory/validate all` (round 1) | FAIL 3/5: lint (5 findings in tests), test 2739 passed, 3 failed, 28 skipped; typecheck, build, screens passed |
| `factory/validate all` (round 2) | FAIL 3/5: lint (formatting), test 2741 passed, 1 failed, 28 skipped; typecheck, build, screens passed |
| `factory/validate lint` | PASS |
| `factory/validate all` (round 3) | PASS 5/5: lint, typecheck (274 files), build, test 2742 passed and 28 skipped, screens 19 passed |

The last run was on the tree that was committed.

The 28 skips are pending later tasks (T044 and bulk or row delete) and the Docker and installer tests,
which do not run in the sandbox.

Screens: I read `review.png`, `review-phone.png` and `review-empty.png`. There is no pager and the
cards are unchanged. I compared `review.png` with its mockup; the differences seen (no Reviewed tab, no
median or history line under a card, seeded data) are not from this task. No mockup covers the loading
or failure states, and no screenshot shows them; the browser tests check them.

The 30 second timeout was not waited out. The test checks the attribute value, then shortens it to
200 ms and confirms that the failure state appears and nothing retries.

## Acceptance Tests Enabled

- AT-129 `test_f05_the_first_50_cards_are_shown_with_a_link_to_the_rest`
- AT-130 `test_f05_reviewing_before_scrolling_never_skips_or_repeats_a_card`
- AT-131 `test_f05_scrolling_to_the_end_adds_the_next_cards_in_place`
- AT-132 `test_f05_a_failed_load_offers_try_again`

All four pass. The other Review acceptance tests pass unedited.

## Standards Additions

- Route query `GET /review?page=N&after=YYYY-MM-DD.id`; HTMX target `review-more` returns
  `review/_more.html`.
- Test id `review-more`; `reload-note` is now part of the page, hidden.
- Attributes `data-review`, `data-card-key`, `data-load-link`, `data-load-error`, `data-reload-note`.
- The `review-pager` test id is gone.

## Assumptions and Follow-ups

- When more than 100 cards wait, the next `#review-more` holds its own hidden `Couldn't load more`, so
  the text stays in the document (not visible) after a successful load.
- Accepted risks from the plan remain: a load in flight during a keyword rule can show an already
  reviewed card; without JavaScript a refused save on an `after` load re-renders offset page N.
- `factory/decisions.md` (Plan entries) and `factory/work/T043/` are left uncommitted, as earlier Build
  commits did not include them.
