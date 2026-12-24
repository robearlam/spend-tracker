# QA Review — T043: Review is one list that loads as the user scrolls

Task: T043
Run: RUN-2026-12-24-T043-QA
Date: 2026-12-24
Reviewed: b858b502665c923cbda7a4571966708f6f29bd69..HEAD (fef833e)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun here and passed 5/5 (test: 2742 passed, 28 skipped; screens: 19 passed). The skips cover later tasks and the Docker and installer tests, which were not run. No T043 criterion depends on them.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | First 50 cards in today's order; a group is one card, never split; no range, Previous, Next or `review-pager` | Met | `review_items` takes merchant keys and then every open member of each; `#review-pager` removed; AT-129; `test_the_link_is_the_last_thing_in_the_list_and_every_card_has_a_key` |
| 2 | `#review-more` is last in the section with the only `rel="next"`; works without JavaScript; `?page=N` without a usable `after` is unchanged | Met | `_more.html`, `_position`; same test; `test_an_unusable_position_is_ignored`; AT-129 |
| 3 | Automatic load near the end, with indicator; failure text and a working Try again | Met | `IntersectionObserver` and `showLoadError` in `app.js`; AT-131, AT-132; error-status and timeout browser tests. The indicator is met by reading the template and the built CSS; no test asserts it (issue 4) |
| 4 | Removals never skip a card; a repeat is dropped and the card on screen is kept | Met | `open_card_keys(before=)`, `tidyReview`; AT-130; `test_a_group_sent_again_is_dropped_and_the_typed_note_stays`; unit position tests |
| 5 | Saves update every affected card on screen; empty state and reload note only in their cases; nothing reloads by itself | Met, except in the race of issue 1 | `page_snapshot(session)`, `card_changes`, the `htmx:beforeSwap` filter, `_reviewed.html`; the rule and reload-note browser tests |
| 6 | Count and badge cover every unreviewed transaction; Undo reloads from the top | Met | `unreviewed_count`; `_back_to_review` unchanged; AT-130; Undo tests pass |
| 7 | Group losing its newest member, and a rule changing cards from several loads, are tested | Met | `test_a_group_that_loses_its_newest_member_is_sent_again_with_the_same_key`, `test_a_keyword_rule_answers_for_the_cards_of_every_load`, `test_the_whole_list_snapshot_reports_changes_beyond_the_first_load` |
| 8 | New visible-only queries in the hidden equivalence test; only optional arguments added | Met | `"review after"` and `"review snapshot"` entries; `after` and `page` default to None |
| 9 | No CSP console errors; no inline script or `style=`; phone width, light and dark | Met | Browser tests record console problems; template test; dark 390 px failure-state test. The loading and failure states have no screenshot |
| 10 | AT-129 to AT-132 enabled and passing; earlier Review acceptance tests unedited | Met | The only acceptance diff is four deleted `skip` decorators; full run passes |

**Screens.** `factory/screens/review.png`, `review-phone.png` and `review-empty.png` were read; the first two beside their mockups. There is no pager and the cards are unchanged. The differences from the mockups (no Reviewed tab, no median or history lines, Hide buttons, seeded data) are not from this task.

**Design and standards.** The code follows the plan and ADR-012. The two departures from the ADR's wording (the `near-end` trigger and dropping off-screen swaps) are in the decision log and pinned by browser tests. No file under `.github/`, `tests/fakes/` or `tests/support/` is in the diff. New tests define no stand-in of an internal interface.

## Correctness Pass Findings

Findings 1 to 3 were checked by reading the code. None of the three scenarios was run.

| # | Finding | Resolution |
|---|---|---|
| 1 | A save made while the next cards load can leave reviewed or out-of-date cards on screen (`static/js/app.js:715-734`) | Confirmed. The filter removes swaps for targets not yet in the DOM, and nothing cancels or repeats the load in flight. Saving a reviewed card gives 404 (`services/review.py:573-575`). Saving a still-open card with the old category counts as a change (line 576), sets it back and, with the box ticked by default, learns a rule. Non-blocking, issue 1 |
| 2 | Without JavaScript a refused save on an `after` load can render a page without the card (`web/routes/review.py:351`) | Confirmed for a stale page only. In normal no-JavaScript use each save reloads, so the `after` page and offset page N hold the same cards. The example's too-long keyword is not normally possible in a browser, because the input has `maxlength="255"`. Non-blocking, issue 3 |
| 3 | A keyboard user who activates Load more payments or Try again loses focus (`web/templates/review/_more.html:13-25`) | Confirmed by reading. The focused control has no id and is swapped out or hidden. Non-blocking, issue 2 |

## Issues

All are non-blocking.

1. **Medium — A save during a load can leave a stale card, and saving that card can undo the rule's category.** `static/js/app.js:715`. A keyword rule applied while a load is in flight can reach cards in that load. They then appear as they were before the save. A reviewed one answers `That item no longer exists. Reload the page.`. One that stays open for another reason shows its old category, and Mark reviewed would restore it and learn a rule from it. The plan lists the first effect as an accepted risk and calls it harmless; it does not cover the second. Does not block: it needs a save in the short time a load is running, on a rule that matches cards in exactly that load. A reload shows the true state, and the rule can be deleted.
2. **Low — Keyboard focus moves to the page body after Load more payments or Try again.** `_more.html:13-25`. Does not block: the cards arrive and the list stays usable, and no criterion covers focus here. A browser would normally resume Tab from about the same place (not checked).
3. **Low — Without JavaScript, a refused save from a stale `after` page can lose the message and typed values.** `web/routes/review.py:351`. Does not block: it needs no JavaScript, a list changed since the page was shown and a refused save together. Nothing is saved.
4. **Low — No test covers the loading indicator.** `_more.html:15`. Removing `Loading more payments…` or its `hx-indicator` would fail no test. Does not block: the markup and the compiled `.htmx-request` class are present.

## Test Coverage Review

Each criterion has a test that would fail without the change, apart from the loading indicator (issue 4). Unit tests cover the load position, the date tie, a group moving below the position and the whole-list snapshot. Route tests cover the fragment, the logged-out redirect, unusable `after` values and the markup. Browser tests cover automatic load, a list shortened by saves, repeats, off-screen swaps, the reload note, error status, network failure and timeout.

Updated integration tests were changed only where they expected the pager, the old next address or the server's reload note, which the PRD allows.

Smaller gaps, none blocking: no browser test saves a rule that changes cards of two loads that are both on screen (the server side is covered), none covers a save while a load is in flight and then lets the load finish with an assertion on what it brings, and the 30 second timeout is checked by shortening it.

## Follow-ups

One candidate follow-up task, "Continuous Review list polish" (T044 adds Delete to the same cards, and a delete during a load has the same race):

- After a save made while a load is in flight, discard that load and ask again, and test it.
- Keep keyboard focus on the first new card, or the link, after Load more payments and Try again.
- Without JavaScript, render a refused card even when it is not on offset page N.
- Assert the loading indicator while a load is held.
