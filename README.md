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

By default the app is published only on `127.0.0.1` (the host's loopback address). Whoever
reaches `/setup` first creates the account, so on a shared network nobody else should be able
to get there before you do.

Stop it with `docker compose down`. Your data stays in the volume; add `-v` only if you want
to delete it.

### Expose it deliberately

To reach the app from another machine, edit the `ports` entry in `docker-compose.yml`, for
example to `0.0.0.0:${SPEND_TRACKER_PORT:-8000}:8000`, or to one of your LAN addresses.

- Create your account first, while it is still loopback-only.
- Put a reverse proxy with TLS in front of it, and set `SPEND_TRACKER_SECURE_COOKIES=true`.

## Configuration

Set these in your shell or in a `.env` file next to `docker-compose.yml` (see `.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `SPEND_TRACKER_PORT` | `8000` | Host port the app is published on (bound to `127.0.0.1`). |
| `SPEND_TRACKER_VERSION` | `latest` | Image tag to run. |
| `SPEND_TRACKER_SECRET_KEY` | empty | Session secret. Leave empty to generate one in the data volume. |
| `SPEND_TRACKER_SECURE_COOKIES` | `false` | Set to `true` when serving over HTTPS. |

Inside the container the data directory is `/data` (`SPEND_TRACKER_DATA_DIR`).

## Back up

Copying the database file while the app is writing to it can give you a corrupt copy. Stop
the app, copy the volume, then start it again:

```
docker compose stop
docker run --rm -v spend-tracker-data:/data -v "$PWD":/backup busybox tar czf /backup/spend-tracker-backup.tgz -C /data .
docker compose start
```

Or take a consistent copy while the app keeps running, using SQLite's online backup through
Python (the image has no `sqlite3` command):

```
docker compose exec app python -c "import sqlite3; s = sqlite3.connect('/data/spend-tracker.db'); d = sqlite3.connect('/data/backup.db'); s.backup(d); d.close(); s.close()"
```

That writes `backup.db` into the volume; copy it out and delete it afterwards.

The CSV export under Settings is a readable copy of your transactions. It is not a way to
restore the app.

## Upgrade

Back up first, then:

```
git pull
docker compose up -d --build
```

Database migrations run automatically on start. `docker compose pull` only applies if you set
`SPEND_TRACKER_VERSION` to a published image tag, and no image is published yet.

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
