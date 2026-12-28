# AGENTS.md: Spend Tracker

Spend Tracker is a free, self-hostable, single-user web app: upload credit card statement PDFs,
see monthly spending by category, review unusual payments, and get rule-based saving advice.
Public open-source project: **no personal data, real merchants, banks or card issuers anywhere**
(code, tests, fixtures, docs, commit messages). Only fictional data. Only identifying string
allowed: `robearlam/spend-tracker`.

Source of truth: `factory/prd.md` (behaviour), `factory/adr/` (decisions), `factory/design/`
(visual target), `factory/standards/` (how to write code, tests and UI).

## Stack

Python 3.12 · uv · FastAPI (sync routes) · Jinja2 + HTMX · SQLAlchemy 2 + Alembic on SQLite ·
pdfplumber · argon2-cffi · Tailwind 4 + daisyUI 5 (built via `nodejs-wheel`) · Chart.js ·
pytest + Playwright · ruff · mypy (strict) · import-linter · bandit · Docker.

## Layout

```
src/spend_tracker/
  cli.py  app.py         console script; composition root (create_app)
  web/                   routers, middleware, templates/, static/   (no db imports)
  services/              use cases; ports.py (Clock, PdfExtractor)  (no fastapi imports)
  db/  pdf/              ORM models, repositories, migrations/; pdfplumber adapter
  domain/                pure logic; thresholds.py holds every tunable constant
  config.py              Settings from SPEND_TRACKER_* env vars
frontend/                tokens.css (copy of design tokens), app.css (Tailwind entry)
scripts/                 build_assets, bump_version, check_repo_hygiene, sample statements,
                         make_icons (favicon files, run by hand; ADR-005)
tests/unit  tests/integration  tests/acceptance  tests/screens
tests/fakes/             one shared fake per port      tests/support/  builders, PDFs, browser
ct/  install/            Proxmox LXC scripts: host + update, and in-container install (ADR-010)
```

Layer rules (cli > app > web > services > db|pdf > domain|config) are enforced by
`lint-imports`; a violation fails `lint`.

## Commands

Always validate through the factory script:

- `factory/validate lint` (ruff, ruff format check, lint-imports, bandit, repo hygiene, and
  shellcheck on the installer scripts once `ct/` exists)
- `factory/validate typecheck` (mypy strict)
- `factory/validate build` (CSS + vendored JS into `web/static/`)
- `factory/validate test` (unit, integration, acceptance; pending ones skipped)
- `factory/validate screens` (renders designed screens to `factory/screens/*.png`)
- `factory/validate all`

Day to day: `uv sync`, `uv add <pkg>` / `uv add --dev <pkg>`, `uv run pytest tests/unit -k name`,
`uv run alembic revision --autogenerate -m "..."`, `uv run spend-tracker serve`.

## Conventions

- Money is integer hundredths (`*_minor`), never float; sign lives in the transaction type.
- Every schema change is a new Alembic revision; never edit a released one.
- A query on transactions leaves hidden rows out (`VISIBLE`) unless ADR-011 says it keeps them.
- Every state-changing route needs CSRF; no inline scripts or `style=` attributes (CSP).
- Templates address static files only through `static_url(...)`, which adds `?v=<version>` (ADR-015).
- Acceptance tests are written first with `@pytest.mark.skip(reason="pending: ...")`; the
  delivering task only deletes the decorator. Never edit their assertions.
- Tests use the shared fakes in `tests/fakes/`; never stub an internal interface inline.
- Logs never contain descriptions, amounts, usernames or passwords.
- UI follows `factory/design/` and the design standard; colours only from tokens.
- Edit files with the editor tools, not shell redirection. Scripts in `scripts/` are
  always run as `uv run python scripts/<name>.py`; they are never executed directly, so
  no executable bit (`chmod`) is needed or used.
