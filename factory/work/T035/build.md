# Build Record — T035: Group a merchant's review cards into one and review them together

Task: T035
Run: RUN-2026-12-22-T035-BUILD
Commit: cc100101d88fed50ce52cb4021f53c295e6e2f45

## Summary

On `/review`, a merchant with two or more open transactions is now one group card with one category
picker, note, rule offer and Mark reviewed (`POST /review/group`). Cards are paged, so a group is
never split, and the "To review" count and nav badge still count transactions. After any reviewing
save, other cards on the page are removed or re-rendered in place, and the submitted card's place
shows what its merchant still has open. Group Undo is left to T036. No migration and no new
dependency.

## Files Changed

- `src/spend_tracker/db/repositories/flags.py`: card count, card keys, open members and open
  transactions queries; removed `unreviewed_page`, `unreviewed_one` and `open_category_ids`.
- `src/spend_tracker/services/review.py`: `ReviewGroup`, `Card`, `update_group`, `card_of`,
  `page_snapshot` and `card_changes` (replacing `review_card` and `sibling_changes`).
- `src/spend_tracker/services/rules.py`: `set_user_categories`; `set_user_category` calls it.
- `src/spend_tracker/web/routes/review.py`: group save route and a shared reviewed response.
- `src/spend_tracker/web/templates/review/`: new `_group.html` and `_group_toast.html`; changed
  `_reviewed.html`, `_card.html` (oob value only) and `index.html`.
- `src/spend_tracker/web/templates/macros/category_select.html`: `keep_label` argument.
- `src/spend_tracker/web/static/js/app.js`: the category dot can gain and lose its colour.
- Tests: new `tests/unit/test_review_groups.py` and
  `tests/integration/test_review_group_routes.py`; old review unit, route and browser tests
  updated for one card per merchant; `tests/support/site.py` drives group cards;
  `tests/screens/test_screens.py` seeds a group.
- `factory/backlog/acceptance.toml`: AT-082 to AT-088 enabled.

## Validation Evidence

Final run of `factory/validate all` on the committed code: **PASS (5/5)**.

| Check | Result |
|---|---|
| lint (ruff, format, import-linter, bandit, hygiene) | PASS, 4 contracts kept |
| typecheck (mypy strict) | PASS, 240 source files |
| build | PASS |
| test | PASS, 2330 passed, 4 skipped |
| screens | PASS, 19 passed |

The 4 skips are AT-089 (group Undo, T036) and three Docker tests that need
`SPEND_TRACKER_DOCKER_TESTS=1`.

Earlier runs in this pass:

- `factory/validate test` after the implementation: FAIL, 12 failed, 2268 passed, 4 skipped (old
  tests that assumed one card per transaction).
- `factory/validate all`, round 1: FAIL (lint, typecheck, 6 tests failed, 2324 passed). Causes:
  one ruff SIM108, a test typing error, a test helper one merchant name short, and two new test
  fixtures whose hand edit swept a flag.
- `factory/validate all`, round 2: FAIL on formatting of one test file only (2330 passed).
- `factory/validate all`, round 3: PASS.

`review.png` and `review-phone.png` were compared with the mockups: group cards sit beside single
cards, match their look, and stack in one column at 390 px with nothing overflowing. The mockups
draw no group card.

## Acceptance Tests Enabled

AT-082, AT-083, AT-084, AT-085, AT-086, AT-087 and AT-088 in
`tests/acceptance/test_f05_review_groups.py`: skip decorators deleted, no assertion changed, all
pass. AT-054 to AT-060 pass with `test_f05_anomalies.py` unedited. AT-089 stays skipped for T036.

## Assumptions and Follow-ups

- The equal SQL statement count for a large and a small group (criterion 13) is tested with
  uniform members, as the plan says. When members differ in which columns a save changes (for
  example some already have the typed note), the ORM flush can split its updates into more
  batches.
- As the plan says, the single card has no `data-swap-errors`, so with JavaScript its 400 refusal
  is still not swapped in. A later task could add it.
- On a phone, each group row's amount sits under its chips (one column, per the plan).

## Standards Additions

- Test ids `review-group`, `review-group-row`, `group-count` and `group-total`.
- Route `POST /review/group` (field `transaction_ids`, ids joined with `.`; `note_included` is `1`
  only when the members' notes matched).
- `category_select` argument `keep_label`; option text `Keep current categories`.
