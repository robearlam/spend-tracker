# Task Plan — T048: Add a favicon and remove the text over the Spend over time chart

Task: T048
Run: RUN-2026-12-24-T048-PLAN
Date: 2026-12-24

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

Every page, including login and create-account, shows the Spend Tracker brand mark as its favicon, and phone home screens get a 180x180 icon. The stray "Spend by month and category" text no longer overlaps the dashboard's "Spend over time" chart, while screen readers still get the chart's data table.

## Acceptance Criteria <!-- required -->

1. Every page that extends `base.html` has three head links, all root-relative under `/static/icons/`: `rel="icon"` for `favicon.ico`, `rel="icon" type="image/svg+xml"` for `favicon.svg`, and `rel="apple-touch-icon"` for `apple-touch-icon.png`. `rel` is exactly `icon` (not `shortcut icon`).
2. All three answer 200 with an `image/*` content type while logged out, both before and after an account exists, with no redirect.
3. `favicon.ico` holds two PNG images, 16x16 and 32x32. `apple-touch-icon.png` is a 180x180 PNG.
4. The mark is the sidebar's `brand` symbol (same path data) in white on a square in the light accent colour from `frontend/tokens.css`, rounded in the SVG and ICO, and is recognisable at 16x16 on light and dark tab backgrounds.
5. The icons are in the built package: the Docker build fails if any of the three is missing from the installed package. No new runtime or dev dependency.
6. The text `Spend by month and category` appears nowhere on the dashboard. The chart's table stays, has `aria-labelledby="over-time-heading"`, and sits inside a `<div class="sr-only">` that renders at most 1x1 px. Heading, legend, chart, table headers and data are unchanged.
7. `CHANGELOG.md` mentions both changes under `[Unreleased]`.

PRD acceptance tests turned on:

- AT-156: `tests/acceptance/test_f01_favicon.py::test_f01_every_page_names_a_favicon_that_needs_no_login`
- AT-157: `tests/acceptance/test_f06_dashboard_caption.py::test_f06_the_spend_over_time_panel_has_no_caption_text`

Out of scope: web app manifest, a root `/favicon.ico` route, icons on the bare 403 and 413 pages, other chart changes.

## Design <!-- required -->

### UI: head links (`templates/base.html`, next to the stylesheet link)

```html
<link rel="icon" href="/static/icons/favicon.ico" sizes="32x32">
<link rel="icon" href="/static/icons/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/static/icons/apple-touch-icon.png">
```

### UI: the mark (`web/static/icons/favicon.svg`)

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
  <rect width="32" height="32" rx="7" fill="#0f766e"/>
  <path transform="translate(4 4)" d="M4 18V11M10 18V6M16 18v-9M22 18H2" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
```

`#0f766e` is `--color-accent` (light) and white is the sidebar's on-accent colour. These literals are allowed by the ADR-005 amendment. No `style=` attributes, scripts or external references.

### UI: dashboard table (`templates/dashboard/index.html`, the "Spend over time" section)

Replace `<table class="sr-only">` and its `<caption>` line with:

```html
<div class="sr-only">
  <table aria-labelledby="over-time-heading">
    <thead>...unchanged...</thead>
    <tbody>...unchanged...</tbody>
  </table>
</div>
```

`sr-only` directly on a table does not shrink it or hide its caption box, which is why the text showed. The wrapper fixes that. Leave the sr-only caption of the "Spend by category" table as it is.

### CLI surface: `scripts/make_icons.py`

Run by hand as `uv run python scripts/make_icons.py`. It takes no arguments and is not part of `build` or `factory/validate`. It reads `favicon.svg` and writes `favicon.ico` and `apple-touch-icon.png` beside it.

No API, route or data model changes.

## Approach <!-- required -->

`/static` is already mounted outside the login gate and is in `OPEN_BEFORE_SETUP` (`web/middleware.py`), and Starlette's `StaticFiles` sets the content types from the file extension. So no Python change in the app is needed: committed files plus three links.

`scripts/make_icons.py` follows the script convention (shebang, module docstring, `main() -> int`, `raise SystemExit(main())`, fully typed, not executable):

- `ico_bytes(images: list[tuple[int, bytes]]) -> bytes`: a pure function that wraps PNGs with `struct`. Header `<HHH` is `0, 1, count`. Each directory entry `<BBBBHHII` is `width, height, 0, 0, 1, 32, len(data), offset`. The PNG blobs follow in order.
- Render with the Playwright sync API and Chromium, one browser and one page. For each size set the viewport to size x size, `set_content` a zero-margin page with the inline SVG sized to the viewport, and `screenshot(omit_background=True)`.
- When `FACTORY_SANDBOX=1`, launch with `args=["--single-process"]` (the same convention as `tests/support/browser.py`). Do not import from `tests`.
- ICO: sizes 16 and 32 from the SVG as it is.
- Touch icon: size 180 from the SVG with ` rx="7"` removed, so it is opaque to the corners. Raise if that substring is not in the file, so a later edit of the mark cannot silently keep transparent corners.

Build writes the SVG with the Write tool, runs the script once and commits its two binary outputs.

Packaging: hatchling already packages everything under `src/spend_tracker` that git does not ignore. No ignore file matches `static/icons/`, so `pyproject.toml` (no `artifacts` entry), `.dockerignore`, the Proxmox scripts and `build_assets.py` stay unchanged. Only the Dockerfile's existing "did it make it into the installed package" `RUN` gets three more `test -f` lines, for `$SITE/spend_tracker/web/static/icons/{favicon.svg,favicon.ico,apple-touch-icon.png}` written out one per line.

Files affected:

- New: `scripts/make_icons.py`, `src/spend_tracker/web/static/icons/` (3 files), `tests/unit/test_icons.py`
- Changed: `web/templates/base.html`, `web/templates/dashboard/index.html`, `Dockerfile`, `tests/unit/test_docker_files.py`, `tests/integration/test_dashboard_browser.py`, the two acceptance files (skip decorators only), `CHANGELOG.md`

## Slices <!-- required -->

1. **Icons**: write `favicon.svg` and `scripts/make_icons.py`, run the script, and add `tests/unit/test_icons.py`. Open the generated PNG touch icon with Read to check the mark is centred and white on teal.
2. **Links**: add the three links to `base.html`. Delete the `skip` decorator of AT-156, plus the `import pytest` and `PENDING` constant it leaves unused (ruff would fail on the import). Change nothing else in the file. Do the same for AT-157 in slice 4.
3. **Packaging**: add the Dockerfile `test -f` lines and extend `test_dockerfile_builds_assets_and_checks_vendored_js_in_image` with the three `icons/...` paths.
4. **Caption**: change the dashboard table, delete the `skip` decorator of AT-157 and add the browser assertion.
5. **Changelog and validate**: under `[Unreleased]`, add "A favicon on every page, and a home-screen icon for phones." to Added, and "The stray text over the dashboard's Spend over time chart is gone." to a Fixed section (create it if absent). Run `factory/validate all`.

## Test Plan <!-- required -->

| Criterion | Proof |
|---|---|
| 1, 2 | AT-156 (setup, login and dashboard; 200, `image/*`, SVG plus fallback). `test_icons.py`: `base.html` is the only template containing `<head`, so every templated page gets the links |
| 3 | `test_icons.py`: `ico_bytes` on two fake PNG blobs gives the right count, sizes, lengths and offsets; the committed ICO has entries 16 and 32, each starting with the PNG signature and with matching IHDR size; the touch icon's IHDR is 180x180 (AT-156 also checks this) |
| 4 | `test_icons.py`: the SVG's path `d` equals the `brand` path in `macros/icons.html`; its rect fill equals the first (light) `--color-accent` in `frontend/tokens.css`; no `<script`, `style=` or `href`. Legibility: QA views the committed touch icon and, if it can render them, the SVG at 16x16 on white and dark backgrounds |
| 5 | `test_docker_files.py` (extended): the three paths are in the check `RUN`. `test_icons.py`: the three files exist, and `is_ignored` from `tests/support/dockerignore.py` is false for each against `.dockerignore`; the wheel target's `packages` in `pyproject.toml` includes `src/spend_tracker`. The Docker build itself runs only where Docker is available (CI); report it as not run in the sandbox |
| 6 | AT-157. New `@pytest.mark.browser` test in `test_dashboard_browser.py`: with data imported, the table found by role `table` and name `Spend over time` has a parent element whose bounding box is at most 1x1. Existing dashboard tests stay green. `factory/validate screens`: compare `factory/screens/dashboard.png` and `dashboard-phone.png` with the mockups, with no text over the chart |
| 7 | Review of `CHANGELOG.md` |

## Risks

- Chromium in the sandbox may fail when `--single-process` renders several viewports on one page. If so, launch a fresh browser per size inside the script.
- The committed binaries do not update when the SVG changes. The script is run by hand (ADR-005), and the tests check sizes, not pixels.
- AT-156 and AT-157 are the only proof for some behaviour. If either looks wrong against the PRD, stop and report it; do not edit it.

## Decisions

Each is recorded in the decision log.

- The touch icon is full-bleed (no transparent corners); the SVG and ICO keep the rounded square. iOS paints transparency black and rounds the icon itself.
- The SVG is a 32-unit square with radius 7 and the sidebar's brand path at stroke 2.4, filling more of the square than in the sidebar, so it stays legible at 16x16.
- "Included in the built package" is checked by Dockerfile `test -f` lines plus offline unit tests, with no wheel build inside pytest (hatchling is not installed in the dev environment). Proxmox needs no change.
- The chart table has no caption at all and is named only by the heading. The month row headers still give the 12-month range.
