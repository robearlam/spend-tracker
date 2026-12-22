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

Then open <http://127.0.0.1:8000> and create your account. The app runs as a non-root user and
keeps everything (database and generated secret) in a Docker volume named `spend-tracker-data`
(Compose prefixes the name with the project name, so use the `docker compose` commands below
rather than the raw volume name).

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
| `SPEND_TRACKER_VERSION` | `latest` | Image tag to run: a release number such as `1.3.0`, or `latest`. |
| `SPEND_TRACKER_SECRET_KEY` | empty | Session secret. Leave empty to generate one in the data volume. |
| `SPEND_TRACKER_SECURE_COOKIES` | `false` | Set to `true` when serving over HTTPS. |

Inside the container the data directory is `/data` (`SPEND_TRACKER_DATA_DIR`).

## Back up

Copying the database file while the app is writing to it can give you a corrupt copy. Stop
the app, archive the data folder to your machine, then start it again:

```
docker compose stop
docker compose run --rm -T app tar czf - -C /data . > spend-tracker-backup.tgz
docker compose start
```

Or take a consistent copy while the app keeps running, using SQLite's online backup through
Python (the image has no `sqlite3` command). The copy is written to `/tmp` inside the
container, copied out to your machine, then deleted:

```
docker compose exec app python -c "import sqlite3; s = sqlite3.connect('/data/spend-tracker.db'); d = sqlite3.connect('/tmp/spend-tracker-backup.db'); s.backup(d); d.close(); s.close()"
docker compose cp app:/tmp/spend-tracker-backup.db ./spend-tracker-backup.db
docker compose exec app rm /tmp/spend-tracker-backup.db
```

The CSV export under Settings is a readable copy of your transactions. It is not a way to
restore the app.

## Upgrading

Back up first (see above). Database migrations run automatically on start, and the data in the
volume is kept.

To run the published image, pull the new one and restart:

```
docker compose pull && docker compose up -d
```

To run a local build from a clone of the repository, update it and rebuild:

```
git pull
docker compose up -d --build
```

A local build shows `v0.0.0`: release numbers belong to the published images.

To stay on one release, set `SPEND_TRACKER_VERSION` in `.env` or your shell to a release number
without the `v`, for example `SPEND_TRACKER_VERSION=1.3.0`. The default, `latest`, follows the
newest release.

The running version is shown in the sidebar footer (`Spend Tracker vX.Y.Z`) and under
Settings > About. See [RELEASING.md](RELEASING.md) for how releases are made and
[CHANGELOG.md](CHANGELOG.md) for what changed.

While the repository is private the image is private too, so run `docker login ghcr.io` before
pulling.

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
