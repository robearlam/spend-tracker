# Spend Tracker

A free, self-hostable, single-user web app. Upload your credit card statement PDFs, see monthly
spending by category, review unusual payments, and get rule-based saving advice. Your data stays
in one SQLite file on your own machine, and the app talks to no outside service.

## Supported statements

Spend Tracker reads text-based PDF statements in three common shapes. All examples here are
fictional.

- **Layout A**: two dates, card digits, `CR` for credits, and a running balance.

  ```
  04/11/2026  31/10/2026  0000  EXAMPLE SUPERMARKET NORTHTOWN    $84.25   $1,192.60
  ```

- **Layout B**: one date with a text month, no balance, minus signs for credits.

  ```
  02 Nov   EXAMPLE FUEL NORTHTOWN     72.10
  ```

- **Layout C**: ISO dates, parentheses for credits, no card digits, no balance.

  ```
  2026-11-01  EXAMPLE STREAMING SERVICE      16.99
  ```

Image-only (scanned) PDFs cannot be read. To try the app with fictional statements, generate
some:

```
uv run python scripts/make_sample_statements.py <folder>
```

## Run with Docker

You need Docker with the Compose plugin.

```
docker compose up -d
```

Then open <http://localhost:8000> and create your account. The app runs as a non-root user and
keeps everything (database and generated secret) in the named volume `spend-tracker-data`.

Stop it with `docker compose down`. Your data stays in the volume; add `-v` only if you want
to delete it.

## Configuration

Set these in your shell or in a `.env` file next to `docker-compose.yml` (see `.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `SPEND_TRACKER_PORT` | `8000` | Host port the app is published on. |
| `SPEND_TRACKER_VERSION` | `latest` | Image tag to run. |
| `SPEND_TRACKER_SECRET_KEY` | empty | Session secret. Leave empty to generate one in the data volume. |
| `SPEND_TRACKER_SECURE_COOKIES` | `false` | Set to `true` when serving over HTTPS. |

Inside the container the data directory is `/data` (`SPEND_TRACKER_DATA_DIR`).

## Back up

With the app running or stopped, archive the volume:

```
docker run --rm -v spend-tracker-data:/data -v "$PWD":/backup busybox tar czf /backup/spend-tracker-backup.tgz -C /data .
```

Or stop the app (`docker compose down`) and copy `spend-tracker.db` out of the volume.

## Upgrade

```
docker compose pull && docker compose up -d
```

Database migrations run automatically on start. Back up first.

## Forgotten password

Reset it from the command line; no email is involved:

```
docker compose exec app spend-tracker reset-password
```

## Develop

```
uv sync
uv run spend-tracker serve
uv run pytest
```

The compiled stylesheet and vendored JavaScript are built, not committed:

```
uv run python scripts/build_assets.py
```

All checks run through `factory/validate all`. Docker tests run only when
`SPEND_TRACKER_DOCKER_TESTS=1`.

## Licence

MIT, see `LICENSE`. Third-party notices are in `THIRD_PARTY_NOTICES.md`. To report a security
problem, see `SECURITY.md`.
