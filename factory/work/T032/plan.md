# Task Plan — T032: Public repository hygiene before the first release

Task: T032
Run: RUN-2026-12-21-T032-PLAN
Date: 2026-12-21

## Goal

Before the first public release, no real retailer or brand name is left in tests, scripts or the README where the project rules forbid one. Those tests use fictional `EXAMPLE ...` merchants and still mean the same thing. The hygiene script warns when CI runs without a local denylist, and the release docs tell the maintainer to run it with their own `.hygiene-denylist`. The starter-rules file is checked and reported on, not changed.

## Acceptance Criteria

1. A search of `tests/`, `scripts/` and `README.md` finds no real brand names outside the exceptions below. A local `.hygiene-denylist` is absent at planning time. Build runs the search with the starter-rule keyword list plus a manual list of well-known brands, and records the result in the build notes as counts per file ("N occurrences in file X"), never repeating a name.
2. Every edited test keeps its meaning (same words, categories, amounts and assertions about behaviour). The same tests pass with fictional names. Where a test depends on a starter-rule keyword, it uses a synthetic starter rule (for pure-function tests that build one with `_starter(...)`), or an `EXAMPLE` merchant the test teaches first by recategorising it.
3. `scripts/check_repo_hygiene.py` prints a warning to stderr, without failing, when `.hygiene-denylist` is absent and the `CI` env var is set. It prints nothing extra locally. It never fails on a missing denylist. The script contains no list of real names.
4. `RELEASING.md` has a short pre-release step saying the maintainer runs `uv run python scripts/check_repo_hygiene.py` with a local, git-ignored `.hygiene-denylist` (one term per line), and does not commit it.
5. The build notes report whether `src/spend_tracker/domain/data/starter_rules.toml` contains real merchant names. Planning finding: it does. It lists global and national brands in nearly every category, so the file's header ("well-known global brands and nationally known ... merchants") is its own allowance. The file is not changed (human ruling pending, see Risks).
6. `factory/validate lint` and `factory/validate all` pass.

PRD acceptance tests (AT-...) turned on: none.

## Design

No UI, route, data or CLI surface change. One script behaviour change (a warning line on stderr in `check_repo_hygiene.py`) and one docs paragraph.

Script: add `def denylist_warning(env: Mapping[str, str], denylist_exists: bool) -> str | None`. It returns a warning string when `env.get("CI")` is truthy and the denylist is missing, otherwise None. `main()` prints it to stderr and carries on. The text is generic, for example `Warning: .hygiene-denylist not found; names are not checked against a local denylist.`

## Approach

The work is mostly mechanical replacement. Build finds the occurrences with `grep -c` over `tests/`, `scripts/`, `README.md`, `RELEASING.md`, `CHANGELOG.md` and `factory/design/`. The starter-rule keywords in `starter_rules.toml` are the search seed (read the file with Read), plus a short list of other well-known brands. Occurrences were found in about 25 test files, mainly `tests/unit/test_rules_service.py`, `test_categories_service.py`, `test_insights_domain.py`, `tests/integration/test_categories_manage_routes.py`, `test_categories_routes.py`, `test_review_routes.py` (lines ~31 and ~502), `test_dashboard_routes.py`, `test_budgets_routes.py`, `test_dashboard_recommendations.py`, `test_categorisation_browser.py` and `test_budgets_browser.py`. `scripts/`, `README.md` and `factory/design/` showed no hits.

Replacement rules:
- Use one consistent mapping per file, such as `EXAMPLE GROCER 1234 SYDNEY`, `EXAMPLE STREAMING`, `EXAMPLE RIDES`. Keep digits, suffixes and word counts so merchant-name normalisation and longest-keyword tests behave identically. Replace the literal in inputs and expected values together.
- Tests that rely on a real starter keyword to categorise a row: teach the `EXAMPLE` merchant first via a learned rule or a category edit, or use `_starter("EXAMPLE ...", CATEGORY)` for pure-function tests. Confirm each test still exercises the same code path (starter vs learned precedence, longest keyword, whole word, disabled starter).
- Integration or acceptance tests that need an uncategorised merchant stay uncategorised, because `EXAMPLE ...` names match no starter rule.

Exceptions, kept untouched and listed in the build notes:
- `tests/acceptance/*`. Acceptance tests are frozen: the testing standard forbids editing their inputs or assertions, and several quote PRD examples that use real names and depend on real starter keywords. Build records the counts per file and escalates for a human ruling (a PRD wording change and a matching acceptance edit).
- `tests/unit/test_starter_rules.py`. It asserts what the shipped starter file contains, so it follows the human ruling on that file.

`.hygiene-denylist` is already in `.gitignore`.

## Slices

1. Survey: run the searches and record the counts per file (no names) in a scratch note kept for the build notes. Read the starter file's keyword list.
2. Replace names in `tests/unit/` (rules, categories, insights domain, categorisation parametrics, merchant, imports, edit, details, review), then run `uv run pytest tests/unit`.
3. Replace names in `tests/integration/` (listed above, including `test_review_routes.py`), then run `uv run pytest tests/integration -m "not browser"` and the browser tests via `factory/validate test`.
4. Hygiene script: add `denylist_warning` and wire it into `main()`. Add `tests/unit/test_check_repo_hygiene.py` (import via `importlib.import_module("scripts.check_repo_hygiene")`).
5. `RELEASING.md`: add the pre-release hygiene step.
6. Re-run the survey. Run `factory/validate lint`, `typecheck` and `all`. Write the build notes with counts only and the starter-file finding.

## Test Plan

- Criterion 1: the repeat survey after replacement, with counts in the build notes. If the local denylist exists, `uv run python scripts/check_repo_hygiene.py` reports clean.
- Criterion 2: the full existing suite (`factory/validate test`) passes with no assertion logic changed. Review the diff to confirm only merchant string literals changed.
- Criterion 3: new unit tests in `tests/unit/test_check_repo_hygiene.py`. These are table-driven cases of (CI set or not) x (denylist present or not) -> warning or None, plus a test that `main()` exits 0 with the warning on stderr when the denylist is absent and `CI=1`. A second test checks that `problems_in` still flags a term that is in the list.
- Criterion 4: a review check that `RELEASING.md` has the step. No automated test.
- Criterion 5: the build notes statement.
- Criterion 6: `factory/validate lint` and `factory/validate all`.

## Risks

- Acceptance tests and `test_starter_rules.py` still contain real names, because they are frozen or tied to the starter-file ruling. The criterion "nothing found" is only met after the human decides. The build notes must state this plainly.
- Replacing a name can change matching: normalisation strips digits or suffixes, so a changed token count could alter merchant keys or longest-keyword results. Keep structure identical and run the tests after each file.
- Some tests pass only because a real starter keyword categorised the row. A naive swap would turn them into "uncategorised" tests. Check each one.
- The build notes and the plan must not repeat the removed names.

## Decisions

- Leave `tests/acceptance/` and `tests/unit/test_starter_rules.py` unchanged and report them — the freeze rule forbids editing acceptance inputs, the PRD examples use those names, and the starter file is a pending human ruling.
- The missing-denylist warning applies only when `CI` is set, goes to stderr and never fails — the task asks for a warning not a failure, and local runs stay quiet because the file is optional.
- Document the maintainer step in `RELEASING.md` rather than the README — it is a release step, and the README is user-facing.
- Replace names with descriptive `EXAMPLE ...` forms that keep digits and token counts — this preserves normalisation behaviour and the tests' meaning.
