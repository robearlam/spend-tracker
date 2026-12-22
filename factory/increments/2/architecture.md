# Architecture Review — Increment 2

Date: 2026-12-22

## Summary <!-- required -->

The existing architecture holds: same stack, layers, data model and styling, with no migration. One new decision is needed for grouping review cards by merchant (ADR-009): paging by card, group save and undo routes, keeping flags so that group Undo returns every transaction, card-level in-place updates, and a change to how the test driver reads the Review page.

## ADR Changes <!-- required -->

- New: `factory/adr/ADR-009-review-cards-grouped-by-merchant.md`.
- Superseded: None.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f05_anomalies.py` — `review_items`: design keeps it working — `Site.review_items` still returns one `TxRow` per open transaction in page order, reading group rows as well as single cards; `services.review.review_items` keeps its signature.
- `tests/acceptance/test_f05_anomalies.py` — `review_update`: design keeps it working — `Site.review_update` keeps its signature and return value and, for a grouped row, submits the group's form; the single-card route and form are unchanged.
- `tests/acceptance/test_f05_anomalies.py` — `review_count`: design keeps it working — the badge still counts transactions; neither the method nor its markup changes.

The driver change belongs to the same task that renders group cards, otherwise AT-060 fails. No inline stand-ins or subclasses of these names exist in the acceptance tests.

## Stack Changes <!-- required -->

None

## Standards Changes <!-- required -->

- `factory/standards/design-standard.md`, section 6: the group card's test ids, element id and form field.
- `factory/standards/coding-standard.md`, Review line: the group routes and the `uncategorised_kept` flag code.
