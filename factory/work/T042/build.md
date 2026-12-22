# Build Record — T042: Show hidden and Unhide

Run: RUN-2026-12-23-T042-BUILD
Commit: a89d6f0

## Summary

All five slices of the plan are done.

- `GET /transactions/hidden` lists hidden transactions of every month, newest first, 50 per page.
- `POST /transactions/{id}/unhide` unhides one and returns to the same page. It is a plain form with no HTMX.
- The transactions list has a `Show hidden` link beside its title, in every state.
- The list's page links moved into `macros/pagination.html` (`page_nav`), used by both pages.
- `README.md` and `CHANGELOG.md` describe hiding, Show hidden and Unhide.
- No migration, no new dependency, no CI change.

## Files Changed

- `src/spend_tracker/db/repositories/transactions.py`: `_records`, `hidden_page`, `count_hidden`
- `src/spend_tracker/services/hidden.py`: `HiddenTransaction`, `HiddenList`, `list_hidden`
- `src/spend_tracker/web/routes/transactions.py`: the two routes and `_hidden_url`
- `src/spend_tracker/web/templates/transactions/hidden.html` (new)
- `src/spend_tracker/web/templates/macros/pagination.html` (new)
- `src/spend_tracker/web/templates/transactions/index.html`: link and pagination macro
- `README.md`, `CHANGELOG.md`
- `factory/backlog/acceptance.toml`: AT-124 to AT-128 enabled
- `tests/acceptance/test_f06_hidden_view.py`: skip decorators, `PENDING` and the unused `pytest` import removed; assertions untouched
- `tests/integration/test_hidden_view_routes.py` (new)
- `tests/integration/test_transactions_browser.py`: phone test for the view and Unhide at 390 px
- `tests/integration/test_cache_headers.py`: `/transactions/hidden` added to `PAGES`
- `tests/unit/test_hidden_service.py`: `list_hidden` order, paging, clamping, empty
- `factory/work/T042/plan.md` (not in the commit): two blank lines added in its Python snippet, see below

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate build` | PASS (1/1) |
| `factory/validate all`, round 1 | FAIL (4/5): `lint` only. `ruff format --check` wanted blank lines in the Python snippet in `factory/work/T042/plan.md` |
| `factory/validate all`, round 2 | PASS (5/5): lint; typecheck (259 source files); build; test 2520 passed, 16 skipped; screens 19 passed |

The skips shown in the output are the installer container tests, which need Docker.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f06_hidden_view.py`, and passing:

- AT-124 `test_f06_show_hidden_lists_it_and_unhide_brings_it_back`
- AT-125 `test_f06_an_unhidden_reviewed_transaction_stays_off_review`
- AT-126 `test_f06_show_hidden_lists_every_month_newest_first`
- AT-127 `test_f06_show_hidden_with_none_hidden`
- AT-128 `test_f06_categories_and_renames_apply_to_hidden_transactions`

## Assumptions and Follow-ups

- The formatting-only edit to `plan.md` is recorded in `factory/decisions.md`. The committed task records need that version, or `lint` fails.
- `plan.md`, this record and `factory/decisions.md` are left uncommitted for the factory's task-records commit.
- The hidden view has no mockup and no screenshot test. Its phone layout is covered by the browser test (no sideways scrolling, Unhide at least 44 x 44 px), and I did not inspect it visually.

## Standards Additions

- Routes: `GET /transactions/hidden`, `POST /transactions/{id}/unhide`.
- `data-testid="hidden-row"`.
- Paged tables use `page_nav(pager, href)` from `macros/pagination.html`.
