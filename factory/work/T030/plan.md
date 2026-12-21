# Task Plan — T030: Running version shown, and upgrades keep data

Task: T030
Run: RUN-2026-12-21-T030-PLAN
Date: 2026-12-21

## Goal

The footer and Settings show the version the app is running, read once from package metadata, and starting a newer version on an existing data directory runs migrations and keeps every transaction. Most of this already works; this task enables the two pending acceptance tests and adds tests that guard the behaviour. It makes an app change only if a test shows a gap.

## Acceptance Criteria

- AT-080 (`test_f10_footer_and_settings_show_the_running_version`) and AT-081 (`test_f10_upgrading_keeps_all_transactions`) in `tests/acceptance/test_f10_releases.py` are enabled by deleting their `@pytest.mark.skip(reason=PENDING_VERSION)` lines only, with docstrings and assertions untouched. Both pass. If either fails, the app is fixed, not the test.
- The `PENDING_VERSION` constant becomes unused once both decorators are gone. Remove that constant line only if ruff flags it; otherwise leave it, since the file's assertions must not change.
- The version has one source, `spend_tracker.version.get_version()`, backed by `importlib.metadata`. Every place it shows agrees: sidebar footer and phone footer in `frame.html`, the Settings card (`data-testid="version"`), the auth pages (`auth.html`, which the login mockup shows as `Spend Tracker v0.1.0`), and `spend-tracker --version`. Existing integration tests already cover the Settings, health/auth page and CLI places, and they must stay green.
- New unit tests for `get_version`: returns the metadata version; returns `0.0.0` when `importlib.metadata.version` raises `PackageNotFoundError`.
- New test that the `pyproject.toml` version equals `importlib.metadata.version("spend-tracker")`, so a stale install after the T028 bump fails the suite.
- New integration test: a data directory migrated only to the older revision `0004` and holding a transaction row is upgraded to head by starting the app. The row survives and `alembic_version` equals the head revision. No released revision is edited.
- No new route and no new template text. Footer and Settings version text still render at 390 px (`factory/validate screens` for `settings` and a phone page).
- `factory/validate all` passes.

PRD acceptance tests turned on: AT-080, AT-081.

## Design

No UI, route or data-model change.

- UI: unchanged. The version already appears in `frame.html` (`hidden lg:block` sidebar footer, `md:hidden` phone footer), `settings/index.html` and `auth.html`. These match `factory/design/design.md` and the login mockup. Build only verifies them, and fixes markup only if the 390 px screens run shows wrapping or overflow.
- CLI: `spend-tracker --version` prints `spend-tracker <version>`. This is unchanged.

## Approach

1. Delete the two `skip` decorators. Run them. The footer and Settings tests should pass straight away, because `templating.py` sets `app_version` from `get_version()`. The upgrade acceptance test only restarts an app already at head, so it should pass too. Record "passed with no app change" in the build notes if so.
2. Add the extra tests listed below. They are what actually prove an older database is upgraded.
3. `get_version` is evaluated once at import in `templating.py`. That is correct for a process that is started once per version, so no change is needed.

Files affected (all tests unless noted):
- `tests/acceptance/test_f10_releases.py`: delete two decorator lines only.
- `tests/unit/test_version.py` (new).
- `tests/integration/test_version_metadata.py` (new). The pyproject-versus-metadata check could instead live in the unit file, but it reads a real file, so it belongs in integration.
- `tests/integration/test_upgrade.py` (new).
- `src/spend_tracker/...` is touched only if a test fails.

## Slices

1. Remove the two skip decorators from `test_f10_releases.py` and run `uv run pytest tests/acceptance/test_f10_releases.py`. Fix the app only if something fails.
2. Add `tests/unit/test_version.py`:
   - `test_returns_the_metadata_version` asserts `get_version() == importlib.metadata.version("spend-tracker")`.
   - `test_falls_back_to_zero_when_not_installed` uses `monkeypatch.setattr("spend_tracker.version.version", raiser)`, where `raiser` raises `PackageNotFoundError`. The patch is on the module-level name `version` that `get_version` uses, and the test asserts `"0.0.0"`. Monkeypatching here is allowed, because it is a unit test of that function.
   - Remove the `# pragma: no cover` on the fallback branch in `version.py` if the coverage config complains. This is optional and trivial.
3. Add `tests/integration/test_version_metadata.py`. Parse `ROOT/pyproject.toml` with `tomllib` and assert `["project"]["version"] == importlib.metadata.version("spend-tracker")`, with a failure message saying to run `uv sync`.
4. Add `tests/integration/test_upgrade.py`:
   - A helper builds an Alembic `Config` with `script_location=MIGRATIONS_DIR` and `config.attributes["connection"]`, and calls `command.upgrade(config, "0004")` inside `engine.begin()`. It is local to the test, and `db/migrate.py` is not changed.
   - Create `tmp_path/"data"` and an engine via `make_engine(Settings(data_dir=...).database_path)`. Migrate to `0004`. Insert one `category`, one `import_batch` and one `"transaction"` via `text()`, using only columns that exist at 0004 (the same SQL pattern as `test_migrations.py`). Dispose the engine.
   - Build the app through the `app_factory` fixture, which uses `tmp_path / "data"`. Its lifespan runs `upgrade_head`.
   - Assert the transaction count is still 1 with the same amount. Assert `alembic_version.version_num` equals the head from `ScriptDirectory.from_config(config).get_current_head()`. Assert a table added after 0004 exists (for example `budget`, from 0009).
5. Run `factory/validate lint`, `typecheck`, `test` and `screens`. Then run `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| Footer and Settings show the running version | AT-080 (the acceptance test also covers the dashboard footer text). `test_settings.py::test_about_shows_the_version_and_an_empty_database`, `test_health.py` (auth page footer) and `test_cli.py::test_version_flag_prints_the_package_version` stay green. |
| Upgrade keeps transactions | AT-081, plus `test_upgrade.py` for a genuinely older schema. |
| `get_version` behaviour | `tests/unit/test_version.py`. |
| Source of truth matches the install | `tests/integration/test_version_metadata.py`. |
| 390 px rendering and no new routes | `factory/validate screens` (settings and a phone page), with no new routes or template text in the diff. |
| Whole suite | `factory/validate all`. |

## Risks

- The AT-081 body only restarts an app already at head, so it is a weak proof of upgrade. The new `test_upgrade.py` covers that and is deliberately a separate test.
- If a migration after 0004 adds NOT NULL columns without defaults, inserting a row at 0004 breaks the upgrade. That would be a real data-loss bug and would need an app fix. The test is what detects it.
- The editable install could be stale on a developer machine, and the metadata test would fail there. That is the intended guard, and the failure message points at `uv sync`.
- `app_factory` fixes the data dir to `tmp_path / "data"`. The test must create the old database there before building the app.

## Decisions

- Keep the auth pages' version line — the login mockup shows `Spend Tracker v0.1.0` under the card, so no change.
- Put the old-revision upgrade test in a new `tests/integration/test_upgrade.py` with a local Alembic helper — no existing helper migrates to a chosen revision, and adding one to `src/` would change production code for a test's sake.
- Target revision `0004` as the "older" revision — it is the first revision containing the `transaction` table, so it is the earliest point where data can be lost.
- Do not change `get_version` or `templating.py` unless a test fails — the task says both already work, and the version is read once at import, which suits one process per release.
