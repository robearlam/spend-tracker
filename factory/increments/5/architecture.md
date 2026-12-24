# Architecture Review — Increment 5

Date: 2026-12-24

## Summary <!-- required -->

The architecture holds: same layers, stack and data model, with no migration. Three things were not covered by earlier decisions.

- **Continuous Review list and delete** (ADR-012). A load is addressed by the position of the last card (`/review?page=2&after=<date>.<id>`), not by offset, so removals never skip a card. `app.js` drops repeats by card key. Saves compare every open card, not one page. Delete asks and then deletes through two new POST routes.
- **Timeframes and bulk changes** (ADR-013). New `week`, `year` and `from`/`to` parameters beside `month`; a pure `domain/periods.py`; new bulk routes that change nothing if the selection is stale or its count differs from what was shown. Row delete reuses the existing delete question.
- **Favicon** (ADR-005 amendment). Committed icon files under `web/static/icons/`, made by `scripts/make_icons.py`.

The dashboard caption needs no decision: remove the `<caption>`, keep the table inside an `sr-only` wrapper and give it `aria-labelledby="over-time-heading"`.

Points for Decomposition:

- Integration tests to update beyond the range and picker checks: the server's reload note and exact next address (`test_review_routes.py`, `test_review_group_routes.py`, `test_review_hide_routes.py`) and the `All months` label (`test_transactions_routes.py`). The reload note is now a hidden element that `app.js` shows.
- The unit tests of the review and transactions services keep working: `review_items`, `page_snapshot` and `list_transactions` only gain optional arguments.
- The new visible-only queries join the hidden equivalence test (ADR-011).

## ADR Changes <!-- required -->

- New: `ADR-012-continuous-review-list-and-delete.md`.
- New: `ADR-013-timeframes-and-bulk-changes.md`.
- Amended: ADR-005 (favicon files), ADR-009 (continuous list; save comparison and empty states), ADR-011 (new visible-only queries).
- Superseded: none.

## Contract Impact <!-- required -->

No acceptance test file has an inline stand-in or subclass. Most reach the app through `tests/support/site.py`, which follows the first `rel="next"` and finds forms by exact `action`; ADR-012 and ADR-013 keep both.

- `tests/acceptance/test_f05_review_groups.py` — `/review`: design keeps it working — the address is unchanged; `after` is an optional parameter
- `tests/acceptance/test_f05_review_groups.py` — `review_items`: design keeps it working — this is the driver method; it follows `rel="next"` to every load, and the service function only gains a keyword-only argument with a default
- `tests/acceptance/test_f05_anomalies.py` — `review_items`: design keeps it working — same driver method, unchanged
- `tests/acceptance/test_f05_hide_review.py` — `review_items`: design keeps it working — same driver method, unchanged
- `tests/acceptance/test_f06_hidden_not_counted.py` — `review_items`: design keeps it working — same driver method, unchanged
- `tests/acceptance/test_f06_hidden_view.py` — `review_items`: design keeps it working — same driver method, unchanged
- `tests/acceptance/test_f01_login.py` — `/transactions`: design keeps it working — `?month=` shows what it did
- `tests/acceptance/test_f06_hidden_view.py` — `/transactions`: design keeps it working — `?month=` and the `Show hidden` link are unchanged
- `tests/acceptance/test_f06_hidden_view.py` — `/transactions/hidden`: design keeps it working — route unchanged; new bulk paths do not collide
- `tests/acceptance/test_f06_hidden_not_counted.py` — `/transactions/{id}/edit`: design keeps it working — route and form unchanged
- `tests/acceptance/test_f08_editing.py` — `delete_transaction`: design keeps it working — the driver uses the unchanged delete question and route; the service function is unchanged
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working — only the hidden table's caption goes
- `tests/acceptance/test_f01_login.py` — `/login`: design keeps it working — only icon links are added to the page head
- `tests/acceptance/test_f09_docker.py` — `/login`: design keeps it working — only icon links are added to the page head
- `tests/acceptance/test_f09_docker.py` — `/setup`: design keeps it working — only icon links are added to the page head
- `tests/acceptance/test_f09_port.py` — `/setup`: design keeps it working — only icon links are added to the page head
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working — only the hidden table's caption goes
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working — only the hidden table's caption goes
- `tests/acceptance/test_f11_proxmox_install.py` — `/setup`: design keeps it working — only icon links are added to the page head

## Stack Changes <!-- required -->

None. `scripts/make_icons.py` uses the Playwright browser already installed for tests and runs under the existing `uv run python scripts/*` permission.

## Standards Changes <!-- required -->

- `factory/standards/design-standard.md`: new section 7 (Review loading and delete, timeframe picker, row and bulk controls, test ids, favicon).
- `AGENTS.md`: `make_icons` added to the scripts in Layout.
