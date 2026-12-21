# Build Record — T032: Public repository hygiene before the first release

Task: T032
Run: RUN-2026-12-21-T032-BUILD
Date: 2026-12-21

## Summary

Real retailer and brand names are removed from the unit and integration tests. Where a test
needs a shipped starter rule, it now takes that rule from the shipped data through a new helper,
`tests/support/starter.py`, so no brand is spelled out in test source. Pure-function tests use
fictional `EXAMPLE ...` names. The plan's other two options (a synthetic `_starter(...)` rule, or
teaching an `EXAMPLE` merchant first) could not cover service and route tests: the rules service
loads the shipped file directly with no injection point, so only a shipped rule can exercise it.
No assertion logic changed; only merchant literals and the values derived from them.

`scripts/check_repo_hygiene.py` gained `denylist_warning`. It prints a warning to stderr, without
failing, when `CI` is set and `.hygiene-denylist` is absent. It prints nothing extra locally and
holds no names. `RELEASING.md` has a new "Before you release" section for the maintainer step.

Survey after the change (counts only, no names; the search used the starter keywords plus a
manual list of well-known brands and payment processors; short common words such as "target"
and "shell" matched code, and those hits were checked by hand and are not brands):

- `tests/unit/test_starter_rules.py`: 14 occurrences (left: it asserts the shipped starter file).
- `tests/unit/test_merchant.py`: 2 occurrences of one payment-processor prefix (left: the merchant
  normaliser strips that prefix, so the test needs it).
- `tests/acceptance/test_f04_categorisation.py`: 9; `test_f05_anomalies.py`: 8;
  `test_f06_dashboard.py`: 6; `test_f07_insights.py`: 19-21 (left: frozen, see below).
- `scripts/`, `README.md`, `RELEASING.md`, `CHANGELOG.md`, `factory/design/` screens: none (one
  generic system-font name in `factory/design/tokens.css`, read-only).
- Every other file under `tests/`: none. Before the change there were 15 files with hits
  outside acceptance and `test_starter_rules.py`.

Starter file finding (criterion 5): `src/spend_tracker/domain/data/starter_rules.toml` does
contain real merchant names (global and national brands in nearly every category). Its header
describes it as well-known global brands and nationally known merchants. It is not changed. This
needs the human ruling named in the plan.

Open for a human ruling (not resolved here): the acceptance tests quote PRD examples that use real
names and are frozen, so the "nothing found" criterion is met only outside those files,
`test_starter_rules.py` and the one processor prefix in `test_merchant.py`.

## Files Changed

- `tests/support/starter.py` (new): `starter(category_key, index)` and `first_by_keyword()`.
- `tests/unit/test_rules_service.py`, `test_categories_service.py`, `test_imports_service.py`,
  `test_review_service.py`, `test_transaction_edit_service.py`,
  `test_transaction_details_service.py`: shipped rules taken from data; one hardware merchant in
  the edit test is now `EXAMPLE HARDWARE`.
- `tests/unit/test_categorisation.py`, `test_merchant.py`, `test_insights_domain.py`: fictional
  names (`ORCHARD`, `EXAMPLE RIDES`, `EXAMPLE FILMS`, `EXAMPLE TUNES`, and so on), same structure.
- `tests/integration/test_categories_manage_routes.py`, `test_categories_routes.py`,
  `test_budgets_routes.py`, `test_budgets_browser.py`, `test_review_routes.py`,
  `test_dashboard_routes.py`, `test_dashboard_recommendations.py`,
  `test_categorisation_browser.py`: shipped rules taken from data.
- `scripts/check_repo_hygiene.py`: `denylist_warning` wired into `main()`.
- `tests/unit/test_check_repo_hygiene.py` (new): table of CI x denylist cases, `main()` exit 0
  with the warning on stderr, no warning locally, and `problems_in` still flags a listed term.
- `RELEASING.md`: "Before you release" section.
- `factory/decisions.md`: two build decisions (via `factory-state`).

## Validation Evidence

- `uv run pytest tests/unit -q -x`: 1411 passed (before the new hygiene tests were added).
- `factory/validate lint`: PASS (ruff, ruff format, lint-imports 4 kept 0 broken, bandit,
  repo hygiene clean).
- `factory/validate all`: PASS (5/5)
  - lint: PASS
  - typecheck: PASS (235 source files, no issues)
  - build: PASS
  - test: PASS, 2199 passed, 3 skipped (Docker tests, need `SPEND_TRACKER_DOCKER_TESTS=1`)
  - screens: PASS, 19 passed
- Lint needed two rounds of line-length and format fixes in files this task edited; no more.

## Acceptance Tests Enabled

None. T032 has no PRD acceptance tests; `factory/backlog/acceptance.toml` is unchanged.

## Assumptions and Follow-ups

- Assumption: taking a rule from the shipped data meets the intent of "keeps its meaning" better
  than a synthetic rule, since these tests check how the app treats the shipped rules.
- If the starter file is later changed after the human ruling, these tests follow it. A ruling
  that drops a category's rules would make `starter(...)` fail loudly with an IndexError.
- Follow-up for the human: decide the starter file, `test_starter_rules.py`, the four frozen
  acceptance files and the PRD examples together.
- Standards Additions: `tests/support/starter.py` as the place for shipped-rule lookups in tests.
- CI: no workflow changed. The new warning shows in CI logs until a denylist is supplied.
