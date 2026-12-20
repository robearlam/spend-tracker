# ADR-002: Code structure and layer boundaries

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The app has a lot of pure business logic (statement reading, merchant normalisation, categorisation rules, duplicate counting, anomaly checks, insights, money and date formatting) that the PRD specifies through many worked examples. That logic must be testable without HTTP, a database or real PDFs, and must not drift into route handlers. The PRD does not prescribe a structure.

## Decision

A `src/` layout with one package, `spend_tracker`, in layers:

```
src/spend_tracker/
  cli.py              # `spend-tracker` console script: serve, migrate, reset-password
  app.py              # composition root: create_app(settings, clock=None, pdf_extractor=None)
  web/                # FastAPI routers, dependencies, middleware (auth, CSRF, headers),
                      #   Jinja filters, templates/, static/
  services/           # use cases (auth, imports, transactions, categories, reports,
                      #   insights, settings, export) + ports.py (Clock, PdfExtractor protocols)
  db/                 # SQLAlchemy models, engine/session, repositories, migrations/ (Alembic)
  pdf/                # pdfplumber adapter implementing services.ports.PdfExtractor
  domain/             # pure logic: money, dates, currencies, merchant, statement_reader/,
                      #   categorisation, duplicates, anomalies, recurring, insights,
                      #   thresholds.py (every tunable constant), data/starter_rules.toml
  config.py           # Settings (pydantic-settings, SPEND_TRACKER_* env vars)
```

Import rules, enforced by **import-linter** contracts in `pyproject.toml` (`[tool.importlinter]`), run by `lint-imports` in `factory/validate lint`:

1. **Layers** (higher may import lower, never the reverse): `cli` > `app` > `web` > `services` > `db | pdf` (independent of each other) > `domain | config` (independent of each other).
2. **Domain is pure** (forbidden contract, `include_external_packages = true`): `spend_tracker.domain` must not import `sqlalchemy`, `alembic`, `fastapi`, `starlette`, `jinja2`, `pdfplumber`, `httpx` or `argon2`.
3. **Services are web-free** (forbidden): `spend_tracker.services` must not import `fastapi`, `starlette` or `jinja2`.
4. **Web never touches the database or PDF adapter directly** (forbidden): `spend_tracker.web` must not import `spend_tracker.db`, `spend_tracker.pdf` or `sqlalchemy`. Routes call services, which return plain dataclasses or Pydantic view models. The request-scoped unit of work comes from a session factory that `app.py` stores on `app.state`; `web/dependencies.py` opens it as an opaque context manager typed by a protocol in `services/ports.py`.

Ports: things the app reaches outside itself through are protocols in `services/ports.py`: `Clock` (now/today) and `PdfExtractor` (bytes to pages of text lines and tables). Real implementations: `services/clock.py:SystemClock`, `pdf/extractor.py:PdfplumberExtractor`. `create_app()` takes optional overrides so tests inject the shared fakes (ADR-003).

Other placement rules:

- Every PRD threshold (3x median, $150, 10%, 20% and $20, 8 purchases under $25, 5 failures / 15 minutes, 12-character passwords, 10 MB / 24 files, 30-day sessions) is a named constant in `domain/thresholds.py`.
- Statement reading is two stages: `pdf/` extracts lines and tables; `domain/statement_reader/` turns lines into transactions, unreadable lines, period, totals and layout signature (ADR-008).
- Top-level `scripts/` holds developer and CI scripts (asset build, fixture PDFs, repo hygiene, version bump, local reader report). They may import `spend_tracker` but nothing imports them. They are always invoked as `uv run python scripts/<name>.py` (validate commands, CI, Dockerfile), never executed directly, so they carry no executable bit and agents never need `chmod` (alternative considered: executable scripts run as `./scripts/x.py`; rejected because it needs a `chmod` permission the factory refuses and gains nothing over `uv run python`).
- `frontend/` holds CSS sources (Tailwind entry, tokens); compiled output goes to `web/static/` (ADR-005).

## Consequences

- A layering mistake fails `factory/validate lint`, not a review.
- The domain layer can be unit-tested exhaustively against the PRD's examples with no fixtures.
- Services own transactions (unit of work): a service function takes a `Session` and commits once.
- Adding a new external dependency means adding a port and a shared fake, never calling it from domain code.

## Alternatives Considered

- **Feature folders** (`imports/`, `insights/`, each with routes, models and logic): reads well per feature, but much of the logic is shared (merchant names, recurring detection, money) and layer rules are harder to express. Rejected.
- **Flat package** (routes call the ORM directly): fastest to start, but the PRD's rules would leak into handlers and the import rules couldn't be checked. Rejected.
- **Architecture tests in pytest** instead of import-linter: possible, but import-linter's layer contract is declarative and well known. Rejected.
