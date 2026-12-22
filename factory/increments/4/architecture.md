# Architecture Review — Increment 4

Date: 2026-12-22

## Summary <!-- required -->

The architecture holds: same layers, stack and UI approach. Two things are new. No decision covered a transaction that is stored but not counted, so ADR-011 records the `hidden` column (revision `0011`), one shared predicate, which queries exclude hidden rows and which keep them, an equivalence test, and the new routes. ADR-009 is amended because review cards gain Hide forms beside their unchanged save forms.

Notes for Decomposition:

- Exclusion (ADR-011's table) and the equivalence test should land before or with the first Hide control, so no build can hide a row that is still counted.
- The import-done page must render when every row of an import is hidden.
- Integration tests that expect a single form in a group card (`tests/integration/test_review_group_routes.py`) need updating. They are not acceptance tests.
- `factory/design/` shows no Hide control, toast or hidden view; follow the design standard.

## ADR Changes <!-- required -->

- New: `factory/adr/ADR-011-hidden-transactions.md`.
- Amended: `factory/adr/ADR-009-review-cards-grouped-by-merchant.md` (section "Amendment (increment 4, Hide)").
- None superseded.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f05_review_groups.py` — `/review`: design keeps it working — the save forms, actions and fields are unchanged; Hide forms are separate and post to `/review/hide`, which the driver does not match.
- `tests/acceptance/test_f05_review_groups.py` — `review_items`: design keeps it working — `services.review.review_items` keeps its signature and the page keeps the test ids the driver reads; with nothing hidden the rows are the same.
- `tests/acceptance/test_f05_anomalies.py` — `review_items`: design keeps it working — same as above.
- `tests/acceptance/test_f08_editing.py` — `delete_transaction`: design keeps it working — Delete's routes and signature are unchanged; only a hidden transaction answers 404, and the test hides none.
- `tests/acceptance/test_f01_login.py` — `/transactions`: design keeps it working — new addresses under it are added; the list is unchanged with nothing hidden apart from the Show hidden link.
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working — route unchanged; same figures with nothing hidden.
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working — route and footer unchanged.
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working — route and login redirect unchanged.

## Stack Changes <!-- required -->

None

## Standards Changes <!-- required -->

- `factory/standards/coding-standard.md`: data rule for hidden transactions (`VISIBLE`, no bare `session.get` for user actions).
- `factory/standards/testing-standard.md`: new visible-only reads join the equivalence test.
- `AGENTS.md`: one convention line for the same rule.
