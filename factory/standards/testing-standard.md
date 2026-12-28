---
name: testing-standard
description: How Spend Tracker is tested (pytest levels, pending acceptance tests, shared fakes, browser and Docker tests, screens); use when writing, enabling or fixing any test.
---

# Testing standard: Spend Tracker

Decision: ADR-003. Run everything through `factory/validate test` (and `screens` for UI).

## Levels

| Folder | Use for | Rules |
|---|---|---|
| `tests/unit/` | `domain/` functions; `services/` with an in-memory SQLite session (`db_session` fixture) and shared fakes | No HTTP, no files, no browser. Table-driven with `pytest.mark.parametrize` for the PRD's examples and edge cases. |
| `tests/integration/` | Routes via `TestClient(create_app(...))` with a temp data dir; Alembic upgrade + model comparison; pdfplumber adapter on generated PDFs; headers, CSRF, cookies, lockout | One app per test (`client` fixture). |
| `tests/acceptance/` | PRD "How you'd know it works" examples, one module per feature: `test_f01_login.py` ... `test_f10_releases.py` | Frozen once written (see below). |
| `tests/screens/` | Screenshots of designed screens for QA | Run by `factory/validate screens` only. |

"Tested" means: every domain function has unit tests covering the PRD examples and edge cases (month ends, leap years, two-digit years, year-spanning statements, DD/MM vs MM/DD, zero-decimal currencies, negative category totals); every route has integration tests for success, unauthenticated redirect and missing-CSRF 403; every PRD example is an active acceptance test by the end of its milestone. New code without tests is not done.

## Acceptance tests: pending until delivered

- Name: `test_fNN_<short_example_name>`, docstring quotes the PRD example it proves.
- Written before the code, pending with pytest's own skip:

  ```python
  @pytest.mark.skip(reason="pending: F4 categorisation")
  def test_f04_learned_rule_applies_next_month(client: TestClient, builders: Builders) -> None:
      """PRD F4: SQ *JOES BARBERS ... next month -> Health & Personal Care, not flagged."""
  ```

- The delivering task turns a test on by **deleting the `skip` decorator only**. It must not change the assertions, inputs or expected text. If a test is wrong against the PRD, stop and report it instead of editing it.
- Never use `xfail` or `pytest.skip()` inside the body for pending work; never mark a whole module skipped.
- Acceptance tests drive the app from outside: HTTP through `TestClient`, the CLI through `spend_tracker.cli.main([...])` with `monkeypatch` of `getpass.getpass` only, or the browser. They seed data through `tests/support/builders.py` and through real imports of generated PDFs, not by inserting ORM rows by hand.
- Assert on what the user sees: visible text, status codes, redirects (`response.headers["location"]`). Parse HTML with the helpers in `tests/support/html.py` (`text_of(response, selector)`), not regexes over raw HTML.
- Amounts in assertions use the PRD's spelling; `tests/support/html.py:money_text("-$15.00")` converts a hyphen minus to the real minus sign `−` that the UI renders.

## Shared fakes (the only stand-ins)

- One fake per port, in `tests/fakes/`:
  - `FakeClock` (`tests/fakes/clock.py`): `FakeClock(now=datetime(2026, 12, 1, 9, 0, tzinfo=UTC))`, `.advance(timedelta(minutes=16))`, `.now`, `.today()`.
  - `FakePdfExtractor` (`tests/fakes/pdf.py`): `pages=[...]` or `pages_by_name={"a.pdf": [...]}` of `ExtractedPage`; set `fail_with = UnreadablePdfError("...")` to make it raise; `calls` records file names.
- Fixtures in `tests/conftest.py`: `fake_clock`, `fake_pdf`, `app_factory(clock=..., pdf_extractor=...)`, `client`, `logged_in_client`, `db_session`, `builders`.
- To run the app as a given version, pass `version=` to `app_factory` (ADR-015); never patch the version.
- Configure behaviour by setting attributes on the fake: `fake_pdf.fail_with = UnreadablePdfError("image only")`. If a test needs behaviour the fake lacks, add a setting to the fake (one change, all tests benefit).
- **Acceptance tests never define their own subclass, stand-in, lambda or monkeypatch of an internal interface** (`Clock`, `PdfExtractor`, services, repositories). The only monkeypatch allowed is `getpass.getpass` for CLI prompts.
- Prefer the real pdfplumber adapter on generated PDFs in acceptance tests; use `FakePdfExtractor` for unit tests of services and for failure cases.

## Synthetic statements

- `tests/support/statements.py` builds PDFs with fpdf2: `layout_a(lines=[...], period=...)`, `layout_b(...)`, `layout_c(...)`, `image_only()`, `no_transactions()`. Fictional merchants (`EXAMPLE ...`, names from the design mockups), card `0000`. Written to `tmp_path`.
- Never commit a real statement or anything derived from one; never name a bank or card issuer in a test.

## Browser tests

- Mark `@pytest.mark.browser`; use the `live_server` and `page` fixtures from `tests/support/browser.py` (Playwright sync API).
- Use only for client-side behaviour: the currency-to-date-format prefill, HTMX drawers/dialogs/toasts, drag-and-drop reorder, chart rendering, CSP violations (listen for `console` errors).
- **Sandbox convention:** when `FACTORY_SANDBOX=1`, the `page` fixture launches a fresh Chromium per test with `args=["--single-process"]` and a single context, and closes both after the test. Otherwise one browser per session, a new context per test. Never open a second context or browser in a test.
- Locate by role and text (`page.get_by_role("button", name="Import 7 transactions")`), not CSS classes.

## Docker and release tests

- Feature 9 tests: `@pytest.mark.docker`, skipped unless `SPEND_TRACKER_DOCKER_TESTS=1` (CI sets it; required there). They use `docker compose -p st-test` with a throwaway volume and always `down -v` in teardown.
- Feature 10 tests: `scripts/bump_version.py` logic (including the next version from release tags, in a temporary git repository), footer/settings version from package metadata, and a structural check of `.github/workflows/release.yml` (only `workflow_dispatch`, `bump` choice input, release job `needs` the test job, and no commit or branch push: only the tag).

## Installer tests (ADR-010)

- Container tests: `@pytest.mark.installer` (register the marker in `pyproject.toml`), skipped unless `SPEND_TRACKER_INSTALLER_TESTS=1`; CI sets it in a step of the `docker` job. They need Docker and the network, so they do not run in the factory's sandbox; report them as not run there.
- They run the shipped scripts unchanged. The source under test is substituted by a `curl` shim inside the container, and the container is removed in teardown.
- What needs no container (ports, paths, the override block, the README command) is a unit test that reads the files.

## Screens (`factory/validate screens`)

- `tests/screens/test_screens.py`: one test per file in `factory/design/screens/*.png`, same name, saving `factory/screens/<name>.png` (full page, light scheme, width 1440, or 390 for `-phone`).
- Seed the mockup's fictional data through `tests/support/builders.py` (`seed_design_dataset()`), so screens look like the mockups.
- A screen whose feature is not delivered is skipped as pending, exactly like acceptance tests.

## Test support added in M1

- `tests/support/html.py`: `form_value`, `labels`, `select_options`, `tag_attribute`, `element_ids`, `form_with_field`, `elements_with_testid`.
- `tests/support/rows.py: insert_rows` writes bulk rows for integration and performance tests (acceptance tests still import through `builders`).
- `tests/support/browser.py`: `create_account`, `log_in_existing(page)`, `read_preview`; the `live_app` fixture is the app that `live_server` serves. `app_factory(secure_cookies=...)` is available.
- `tests/support/site.py`: the `Site` driver; a task implements the driver methods its tests call and the stub's docstring names the owner.

## Hidden transactions (ADR-011)

- A new visible-only read of `transaction` is added to the equivalence test: the same data with rows hidden and with those rows deleted gives equal results.

## Hygiene

- Tests are independent and order-free; no shared database between tests; no network.
- Fixed dates via `FakeClock`; never depend on today's date.
- No `time.sleep` (use Playwright's auto-waiting or `FakeClock.advance`).
- `assert` is fine in tests (ruff `S101` is ignored under `tests/`).
