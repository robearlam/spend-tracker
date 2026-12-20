# Skeleton (RUN-2026-12-20-PROJECT-SKEL)

## Summary

The walking skeleton is a Python 3.12 FastAPI app (sync routes) in the layered `src/spend_tracker/` layout of ADR-002, built with uv.

- **End-to-end path:** `GET /healthz` returns `ok`, and `GET /` renders the dashboard's empty state inside the designed shared frame (sidebar, phone top bar and nav drawer). The frame has the brand, the seven nav items, the version read from package metadata, and the token stylesheet linked first. Each path has passing tests. The `spend-tracker` console script has `--version`, `serve` and `migrate`.
- **Layers and rules:** `domain`, `services` (with `ports.py` holding the `Clock` port and `SystemClock`), `db`, `pdf`, `web`, `app` (composition root, `create_app(settings, clock=...)`), `cli` and `config`. The four import-linter contracts from ADR-002 run in `lint` and pass.
- **Data:** SQLAlchemy 2 engine (foreign keys, WAL and busy timeout pragmas), Alembic migrations that ship inside the package, and the first revision (`account` table). `create_app`'s lifespan runs `upgrade head`. A test applies all revisions to an empty database and asserts no difference from the models.
- **Security:** a middleware adds the ADR-006 headers (CSP with no inline script or style, nosniff, frame deny, referrer policy) to every response. Tests check them, and check that the page has no `style=` attribute or inline script.
- **Front end (ADR-005):** `frontend/tokens.css` is a verbatim copy of `factory/design/tokens.css`. `frontend/app.css` is the Tailwind 4 entry with daisyUI 5 (`themes: false`), one `spendtracker` theme mapped onto tokens, `@theme inline` `ui-*` and `chart-*` aliases, and the `.cat-1` to `.cat-13` classes. `scripts/build_assets.py` runs `npm ci` (Node from the `nodejs-wheel` dev dependency, skipped when `node_modules` is current), builds `static/css/app.css`, and copies `htmx.min.js` and `chart.umd.min.js` to `static/vendor/`. HTMX and Chart.js are vendored from the pinned `package-lock.json` (htmx.org 2.0.11, chart.js 4.6.3, tailwindcss and `@tailwindcss/cli` 4.3.5, daisyui 5.8.3), so no `factory-fetch` was needed. Both outputs are git-ignored.
- **Tests:** pytest with `tests/unit`, `tests/integration`, `tests/acceptance` (empty for now) and `tests/screens`. Shared `FakeClock` in `tests/fakes/`, fixtures `fake_clock`, `app_factory` and `client` in `tests/conftest.py`. `.env*` files are ignored by the runner (`--ignore-glob=.env*`).
- **Browser convention (D-050):** `tests/support/browser.py` provides `live_server` (uvicorn in a thread on a free port with a temp data dir) and `page`. With `FACTORY_SANDBOX=1` each test launches a fresh Chromium with `--single-process`, uses one context, and closes both. Otherwise one browser serves the session. `tests/screens/test_screens.py` has one test per mockup PNG (19). `dashboard-empty` renders and saves `factory/screens/dashboard-empty.png`. The other 18 are skipped as `pending: <feature>`.
- **Repo hygiene:** `scripts/check_repo_hygiene.py` (home paths, emails other than noreply, card-like numbers, optional git-ignored `.hygiene-denylist`). It skips the factory-managed `factory/`, `.factory/` and `.claude/`.
- **Not in the skeleton (later tasks):** no auth, no CSRF middleware, no `PdfExtractor` port, Dockerfile, compose file, release workflow, LICENSE, CHANGELOG, or nav targets beyond `/` (the other nav links point at planned routes that return 404 until delivered). The footer shows the version only. "Signed in as" and Log out come with Feature 1.

Deviation from the standards: none. The ADR-005 note about the 768 to 1023 px icon-only sidebar is built (labels use `lg:`, the sidebar is `md:w-16`).

## Environment Check

- `uv` (0.13.x) on PATH. It supplies Python 3.12 (`.python-version`) and Node through the `nodejs-wheel` dev dependency, so no system Node or `python3.12` is needed.
- Network (sandbox allowlist): `pypi.org`, `files.pythonhosted.org`, `registry.npmjs.org`. No env vars are needed (`[environment] env_vars = []`); the app reads optional `SPEND_TRACKER_*` variables.
- **Chromium was not installed in this session.** Playwright 1.66.1 (the lockfile version) wants `chromium_headless_shell-1260`, and sandboxed sessions don't install browsers (D-051). The two browser tests (`test_dashboard_is_styled_and_has_no_console_errors` and the `dashboard-empty` screen) therefore did not run here. Locally they skip with an explicit reason; in CI (`CI` set) a missing browser is an error. **The browser convention was written but not run.** The driver should install Chromium for the lockfile's Playwright version outside the sandbox, and the first session after that should run `factory/validate test screens` to confirm both.

## Validation Evidence

`factory/validate all`, run from the committed tree:

```
PASS  lint       (ruff check, ruff format --check, lint-imports 4 kept / 0 broken, bandit, repo hygiene: clean)
PASS  typecheck  (mypy strict: no issues found in 39 source files)
PASS  build      (Built src/spend_tracker/web/static/css/app.css and 2 vendored files)
PASS  test       (10 passed, 1 skipped: the browser test, Chromium not installed here)
PASS  screens    (19 skipped: 18 pending, 1 for missing Chromium)
RESULT: PASS (5/5 passed)
```

Not verified locally: the CI `pip-audit` step (it runs in a pipe, which the sandbox's command rules don't allow) and the browser tests (above).

## Validator Self-Test

- `[[selftest]] lint` plants `tests/factory_selftest_lint.py` containing `import os`. `uv run ruff check .` covers the whole repo, so the unused import fails `factory/validate lint` (F401).
- `[[selftest]] test` plants `tests/unit/test_factory_selftest.py` containing a failing assertion. `tests/unit` is in pytest's `testpaths`, so it fails `factory/validate test`.
- Both folders are also covered by mypy, and `tests/` is a package, so a planted file doesn't clash with existing modules. I did not plant either file myself.

## Repository

- Commit: `Skeleton: FastAPI app with health check and framed dashboard page, Tailwind/daisyUI build, migrations, tests and CI (RUN-2026-12-20-PROJECT-SKEL)` on `main`. The factory publishes.
- CI: `.github/workflows/ci.yml`. It runs on `pull_request` and on `push` to `main`, and has one job named exactly `validate` on `ubuntu-latest`. Steps: `actions/checkout@v4`, `astral-sh/setup-uv@v6` (cache on), `actions/setup-python@v5` (3.12, for `factory/validate`), `uv sync --locked`, `uv run playwright install --with-deps chromium`, `factory/validate all`, then `uv export --locked --no-hashes --format requirements-txt --no-emit-project` piped into `uv run pip-audit --strict -r /dev/stdin`.
- External services: none (ADR-003), so there are no service containers, contract tests or `<SERVICE>_TEST_REQUIRED` variables. There is no `factory/packs/`.
- ADR-007 describes a second `docker` job and a release workflow. They come with the Docker and release tasks. ADR-007 also splits `checks` and `docker` jobs, but the factory requires a single job named `validate`, so the Docker job will need to be a step or a second, non-required job.
- `.gitignore` covers `.venv/`, caches, `node_modules/`, compiled CSS and vendored JS, `data/`, `*.db`, and `.hygiene-denylist`.
