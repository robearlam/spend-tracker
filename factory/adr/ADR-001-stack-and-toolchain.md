# ADR-001: Stack and toolchain

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The PRD names the runtime stack: Python 3.12, FastAPI, Jinja2 + HTMX, SQLite via SQLAlchemy 2 and Alembic, pdfplumber, Chart.js, Tailwind CSS with daisyUI, Docker and GitHub Actions. It does not name the package manager, test, lint or type-check tools, the ASGI server, the password-hashing library or how the CSS is built. The development machine has `uv` on PATH but no system Node.js, no `python3.12` and no Docker in the agents' sandbox. Every session's shell runs in an OS sandbox that can only reach the hosts listed in `factory/stack.toml` (never `github.com`).

## Decision

Runtime (pinned in `pyproject.toml`, locked in `uv.lock`):

- **Python 3.12** (`requires-python = ">=3.12,<3.13"`, `.python-version` = `3.12`), interpreter managed by uv.
- **FastAPI** with **sync** route functions; **uvicorn[standard]** as the server.
- **Jinja2** templates (FastAPI `Jinja2Templates`), **HTMX 2.x** for partial updates.
- **SQLAlchemy 2.x** (typed `Mapped[]` ORM, sync engine) + **Alembic**; SQLite file database.
- **pdfplumber** for PDF text and table extraction.
- **argon2-cffi** (`PasswordHasher`, argon2id) for passwords.
- **pydantic-settings** for configuration from `SPEND_TRACKER_*` environment variables.
- **python-multipart** for uploads.
- **Chart.js 4.x** (UMD build), **Tailwind CSS 4.x** with **daisyUI 5.x** (ADR-005).
- CLI: the console script `spend-tracker` (`[project.scripts]`) built on stdlib `argparse` + `getpass`.

Toolchain:

- **Package manager: uv.** `uv sync --locked` installs; `uv add` / `uv add --dev` adds; every tool runs through `uv run`. Dev dependencies live in `[dependency-groups] dev`.
- **Tests: pytest**, with FastAPI's `TestClient` (httpx) for HTTP-level tests and **Playwright for Python** (`playwright` package, sync API, our own fixtures, not `pytest-playwright`) for browser tests. **fpdf2** (dev only) generates the synthetic statement PDFs.
- **Lint: ruff** (`ruff check` + `ruff format --check`), **import-linter** (`lint-imports`) for layer contracts (ADR-002), **bandit** (high severity fails), and `scripts/check_repo_hygiene.py` (no personal data; ADR-007).
- **Type check: mypy** in strict mode over `src`, `tests` and `scripts`.
- **Front-end build without system Node:** the dev dependency **nodejs-wheel** supplies `node`/`npm`/`npx` from PyPI, so `uv run npm ci` installs the pinned `package.json` / `package-lock.json` (Tailwind CLI, daisyUI, htmx.org, chart.js) from the npm registry. `scripts/build_assets.py` runs the Tailwind build and copies the vendored JS into the static folder.
- **Security tooling:** `pip-audit` (CI, every push) and `bandit` (in `lint`).

Commands (see `factory/stack.toml`): `lint`, `typecheck`, `build`, `test`, `screens`, all through `factory/validate`.

## Consequences

- One toolchain (uv) installs everything, including Node for the CSS build; nothing needs installing globally and the sandbox only needs `pypi.org`, `files.pythonhosted.org` and `registry.npmjs.org`.
- uv must already have a 3.12 interpreter in its managed-Python folder (uv downloads interpreters from GitHub, which the sandbox cannot reach). CI uses `astral-sh/setup-uv` and gets one normally.
- Sync routes and a sync SQLAlchemy engine keep code simple; FastAPI runs sync routes in its thread pool, which is plenty for a single user.
- `nodejs-wheel` is an unusual dependency; if it ever breaks, the Tailwind build can move to a Node stage in the Dockerfile and `actions/setup-node` in CI without touching app code.

## Alternatives Considered

- **pip + venv / Poetry / PDM** instead of uv: uv is already on the machine, fastest, and has a lockfile with hashes. Rejected the others.
- **System Node.js / Tailwind standalone binary:** Node is not installed; the standalone binary downloads from GitHub, which the sandbox cannot reach. Rejected for local work (Node via `nodejs-wheel` instead).
- **pytest-playwright plugin:** its session-scoped browser fixture conflicts with the sandbox rule of one single-process Chromium per test (ADR-003). Rejected in favour of a small fixture module.
- **pyright** instead of mypy: both fine; mypy is the more conventional choice with SQLAlchemy 2 typing. **flake8 + black + isort**: ruff replaces all three.
- **Typer/Click** for the CLI: one command with two prompts does not justify a dependency; argparse + getpass.
- **passlib** for hashing: unmaintained; argon2-cffi is the reference binding.
- **Async SQLAlchemy / aiosqlite:** extra complexity with no benefit for one user on SQLite.
