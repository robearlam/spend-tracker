# ADR-003: Testing strategy, acceptance tests and shared fakes

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The PRD has ten features, each with a "How you'd know it works" list of concrete examples. Those become executable acceptance tests, written before the code and kept pending until the delivering task turns them on. Some behaviour lives in the browser (currency-to-date-format prefill, HTMX drawers and dialogs), some in a CLI (`reset-password`), some in Docker (Feature 9) and some in GitHub Actions (Feature 10). Tests run inside an OS sandbox where Chromium cannot use its normal multi-process mode on macOS. There are no external services: no third-party APIs, no database the app doesn't own.

## Decision

**Runner:** pytest, configured in `pyproject.toml`: `testpaths = ["tests/unit", "tests/integration", "tests/acceptance"]`, `addopts = "-ra --strict-markers --strict-config"`, `xfail_strict = true`. Markers: `browser`, `docker`, `screens`.

**Levels and folders:**

| Level | Folder | What | Speed |
|---|---|---|---|
| Unit | `tests/unit/` | `domain/` and `services/` with the shared fakes and an in-memory SQLite session; no HTTP | ms |
| Integration | `tests/integration/` | HTTP via `TestClient` against `create_app()` with a temp data dir; Alembic migrations (`upgrade head` then compare to models); pdfplumber adapter on generated PDFs; security headers, CSRF, cookies | < 1 s each |
| Acceptance | `tests/acceptance/` | One module per PRD feature, `test_f01_login.py` ... `test_f10_releases.py`, one test per "How you'd know it works" example. HTTP-level by default; browser-level (`@pytest.mark.browser`) only where the behaviour is client-side; CLI via `subprocess` running `uv run spend-tracker` or calling `cli.main([...])` with patched `getpass` | seconds |
| Screens | `tests/screens/` | Renders each designed screen for QA (ADR-005); not in `test` | seconds |

**Acceptance tests are pending until delivered.** Each acceptance test is written up front with pytest's own skip mechanism:

```python
@pytest.mark.skip(reason="pending: F2 import")
def test_f02_layout_a_example(...) -> None:
    """PRD F2: Layout A example -> 7 transactions, November spend $93.35."""
```

The task that delivers the behaviour turns it on by deleting the `skip` decorator, nothing else. The assertions of an acceptance test are frozen once written; a task may change only the shared support code it uses (fakes, builders, page helpers). `xfail` is never used for pending work. `factory/validate test` always runs the acceptance folder, so pending tests show as skipped and active ones must pass.

**Shared fakes (D-044).** One fake per port, in `tests/fakes/`, configurable by attributes:

- `tests/fakes/clock.py: FakeClock(now=datetime(...))`, with `advance(timedelta)`; used for session expiry, lockout windows and "this month".
- `tests/fakes/pdf.py: FakePdfExtractor(pages=[...])`; `fail_with = UnreadablePdfError(...)` makes every call raise; `pages_by_name` returns per-file content for multi-file uploads.

Tests get them through fixtures in `tests/conftest.py` (`fake_clock`, `fake_pdf`, `app_factory(clock=..., pdf_extractor=...)`). Acceptance tests never define their own subclass, stand-in or monkeypatch of an internal interface; if a test needs new fake behaviour, the shared fake gains a setting. Test data comes from shared builders in `tests/support/` (`builders.py` seeds an account, categories and transactions through services; `statements.py` builds synthetic PDFs).

**Synthetic statements.** `tests/support/statements.py` uses fpdf2 to build Layout A, B and C PDFs (fictional merchants, card `0000`) on demand into `tmp_path`; acceptance tests use the real pdfplumber adapter on them. `scripts/make_sample_statements.py` writes the same PDFs to a folder for manual trials and README examples. No real statement is ever committed. The PRD's local reference statement is checked only with `uv run python scripts/reader_report.py <path>`, which prints counts and pass/fail and nothing from the statement; it is never copied into the project, and if the sandbox cannot read it the check is reported "not run".

**Browser tests.** `tests/support/browser.py` (registered via `pytest_plugins` in `tests/conftest.py`) provides `live_server` (uvicorn in a thread on a free localhost port, temp data dir) and `page`. Playwright's Chromium is installed by the factory driver (`playwright install chromium` in CI). **Sandbox convention:** when `FACTORY_SANDBOX=1` is set, each test launches its own Chromium with `args=["--single-process"]` and uses exactly one context in it, closing both at the end; otherwise one browser per session and a new context per test.

**Docker tests.** Feature 9 acceptance tests (`@pytest.mark.docker`) run `docker compose` against the real image. They skip unless `SPEND_TRACKER_DOCKER_TESTS=1`; CI sets it in the `docker` job, so they are required there. Feature 10 is tested through its logic: `scripts/bump_version.py` (pure function `bump(version, part)`), the footer reading the installed package version, and a static check of `.github/workflows/release.yml` (dispatch-only trigger, test job gating the release job). Publishing is never exercised by the factory.

**External services: none.** The app talks to no third-party API and owns its SQLite database, so there are no contract tests and no CI service containers. The only real external systems are Docker (covered by the Docker tests above) and GitHub/GHCR in the release workflow (maintainer-run, not testable by the factory). If an external service is ever added, it gets a port, a shared fake, and contract tests against a pinned real instance gated by `<SERVICE>_TEST_REQUIRED=1` in CI.

**Coverage meaning "tested":** every domain function has unit tests including the PRD's worked examples and edge cases (month ends, two-digit years, year-spanning statements, DD/MM vs MM/DD); every route has at least one integration test for its happy path, auth redirect and CSRF rejection; every PRD example is an active acceptance test by the end of its milestone.

## Consequences

- The acceptance suite is the executable PRD; progress is visible as skipped vs passing counts.
- Interface changes touch `tests/fakes/` and `tests/support/` once instead of frozen tests.
- Browser tests are slower in the sandbox (a browser per test); keep them to client-side behaviour.
- Docker and release behaviour are only verified in CI or by the maintainer.

## Alternatives Considered

- **pytest-bdd / Gherkin** for acceptance: adds a translation layer over examples that are already precise. Rejected.
- **Custom `pending` marker** mapped to skip: the plain `pytest.mark.skip(reason="pending: ...")` is the runner's own mechanism and needs no plugin. Rejected.
- **Committing generated fixture PDFs:** binary churn and drift from the generator; generating on demand is fast. Rejected (the sample script covers manual use).
- **Mocking with `unittest.mock` inside acceptance tests:** couples frozen tests to internal call shapes. Rejected in favour of shared fakes.
- **Selenium** for browser tests: Playwright is faster and already available to the factory.
