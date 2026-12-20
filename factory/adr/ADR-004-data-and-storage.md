# ADR-004: Data and storage

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The PRD names SQLite via SQLAlchemy 2 with Alembic migrations, a single data file that is easy to back up, data on a Docker named volume, migrations on start-up, server-side session invalidation, and amounts stored exactly as printed. It leaves open the money representation, where the data lives, how import previews are held between upload and confirm (PDFs must not be kept), and the main tables.

## Decision

**Location.** `SPEND_TRACKER_DATA_DIR` (default `./data` when run from source, `/data` in the Docker image, mounted from the named volume `spend-tracker-data`). It holds `spend-tracker.db` and, when `SPEND_TRACKER_SECRET_KEY` is unset, `secret_key` (generated with `secrets.token_urlsafe(48)` on first start, file mode 0600).

**Engine.** One sync SQLAlchemy engine per process; on connect: `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`. Request-scoped sessions, one commit per service call.

**Migrations.** Alembic, scripts in `src/spend_tracker/db/migrations/` (shipped inside the package). `spend-tracker serve` and the FastAPI lifespan run `upgrade head` before serving; `spend-tracker reset-password` does too. Every schema change is a new revision; an integration test applies all revisions to an empty database and asserts no differences from the models (Alembic `compare_metadata`). Migrations never drop user data without a MAJOR version bump (ADR-007).

**Money.** Integer hundredths in `INTEGER` columns named `*_minor` (`1500` printed as JPY is `150000`; `54.20` is `5420`), always positive, with the sign carried by `type` (`purchase`, `refund`, `repayment`). In Python, `domain.money.Money` wraps `Decimal` for parsing and display. Spend sums are done in SQL on integers. Display rounds to the currency's decimals (0 for JPY/KRW) only at render time. Never `float`.

**Dates.** `DATE` columns (ISO). Timestamps are UTC `DATETIME` (`created_at`, `last_seen_at`), timezone-aware in Python.

**Main tables** (Skeleton creates the first, later tasks add their own revisions):

- `account` (one row: username, argon2id hash, currency, date_format, date_format_set_by_user), `login_attempt` (timestamp, success) for lockout, `user_session` (sha256 of token, csrf secret, created_at, last_seen_at).
- `category` (name unique case-insensitive via `name_key`, colour index, sort order, `is_other`), `budget` (category, monthly amount_minor).
- `learned_rule` (kind `merchant` | `keyword`, value, category, created_at), `starter_rule_setting` (starter rule key, enabled, category override after rename/delete), `merchant_alias` (from_merchant, to_merchant).
- `import_batch` (created_at, file names, statement period, imported count, duplicate count), `statement_layout` (header signature, date column choice, has_balance flag).
- `transaction` with **original** columns (`original_date`, `original_amount_minor`, `original_description`, `original_type`) used only for duplicate detection and "Revert", and **effective** columns (`date`, `amount_minor`, `type`, `merchant`, `category_id`, `note`, `edited`, `categorised_by` (`starter` | `learned` | `user` | `none`), `reviewed`), plus `import_batch_id` (ON DELETE CASCADE). Indexes on `(date)`, `(merchant)`, `(category_id, date)` and `(original_date, original_amount_minor, original_description)`.
- `flag` (transaction, reason code, reason params JSON) for Feature 5; `dismissed_recommendation` (kind, key, amount_minor) for Feature 7.
- `pending_import` (id, created_at, expires_at, payload JSON of the parsed preview). The PDF bytes are parsed in memory and discarded; only the parsed transactions wait here, for 1 hour, until confirm or cancel. A restart before confirm keeps the preview until expiry; expired rows are purged on each new upload.

Starter rules and default categories are **data files in the package** (`domain/data/starter_rules.toml`, default category list in `domain/categories.py`), referenced by stable keys; default categories are inserted by the account-creation service, not by a migration.

**Export.** CSV export streams effective and original columns; cells beginning with `=`, `+`, `-`, `@` are prefixed with `'`.

## Consequences

- Backup is copying one volume (or the `.db` file with the app stopped); the README says so.
- Integer money makes the PRD's totals (e.g. `$93.35`, `$515.76/year`) exact in SQL and Python.
- Keeping original and effective columns side by side makes duplicate detection, "Edited" markers and revert simple, at the cost of wider rows.
- About 20,000 transactions with the indexes above keep dashboard aggregates well under the 1-second target.

## Alternatives Considered

- **`Numeric` / Decimal columns:** SQLite stores them as floating point, so SQL sums can drift. Rejected.
- **Separate `transaction_edit` table:** cleaner history but every report would need a join or a view. Rejected.
- **Holding previews in process memory:** lost on restart, and awkward with multiple workers. Rejected for a table.
- **Seeding defaults in a migration:** couples data to schema and would re-create deleted defaults on fresh installs only. Rejected.
