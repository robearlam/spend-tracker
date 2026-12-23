# T048 — Add a favicon and remove the text over the Spend over time chart
Epic: E17
Milestone: M7
Depends on: None
Size: S
Priority: 50
Acceptance tests: AT-156, AT-157

## Summary

Every page has the brand mark as its favicon, and the dashboard's stray caption no longer shows (PRD 005, ADR-005 amendment).

## Scope

In scope: `scripts/make_icons.py` and the committed files under `web/static/icons/`; the head links; the dashboard table; packaging in the Docker image and Proxmox install; `CHANGELOG.md`.

Out of scope: a web app manifest; icons on the bare 403 and 413 pages; other chart changes.

## Acceptance Criteria

- Every templated page, including login and create-account, links an SVG icon, a PNG or ICO fallback and a 180x180 PNG `apple-touch-icon`, all from `/static/icons/` and served without a login. No new runtime dependency.
- The mark is the sidebar's white symbol on the accent rounded square, recognisable at 16x16 on light and dark tabs.
- The icons are included in the built package (checked by a test).
- The `Spend by month and category` caption is gone; the screen reader table stays, invisible (inside an `sr-only` wrapper), with `aria-labelledby="over-time-heading"`. Heading, legend, chart and data are unchanged.
- AT-156 and AT-157 are enabled and pass.

## Notes

`scripts/make_icons.py` is run as `uv run python scripts/make_icons.py`.
