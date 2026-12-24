# ADR-005: User interface, styling layer and the binding design

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The PRD names Tailwind CSS with daisyUI, Chart.js and HTMX, and points to `factory/design/` (design notes, `tokens.css`, 19 mockups as HTML + PNG at 1440 px desktop and 390 px phone). The design is binding. The CSP forbids inline scripts, third-party origins and CDNs, so every asset is served locally. Light and dark mode follow the system. There is no system Node.js (ADR-001).

## Decision

**Styling layer: Tailwind CSS 4 + daisyUI 5, compiled at build time.**

- Sources in `frontend/`: `frontend/tokens.css` is a **verbatim copy** of `factory/design/tokens.css` (the single source of every colour, size, radius, shadow and font; `factory/` may be removed before publication, so the app keeps its own copy). `frontend/app.css` is the Tailwind entry: `@import "tailwindcss"`, `@import "./tokens.css"` (unlayered, so token values override Tailwind's defaults of the same name such as `--text-sm`, `--radius-lg`, `--shadow-sm`, `--font-sans`), `@plugin "daisyui" { themes: false; }`, and **one** custom daisyUI theme `spendtracker` (`default: true`) whose colours are `var()` references to tokens (`--color-primary: var(--color-accent)`, `--color-primary-content: var(--color-text-on-accent)`, `--color-base-100: var(--color-surface)`, `--color-base-200: var(--color-bg)`, `--color-base-300: var(--color-border)`, `--color-base-content: var(--color-text)`, `--color-success: var(--color-positive)`, `--color-warning`, `--color-error: var(--color-danger)`, `--color-info`, radii from `--radius-*`). It does not redefine `--color-accent` (tokens own that name). Because `tokens.css` swaps values under `prefers-color-scheme: dark`, the one theme gives both light and dark mode with no toggle.
- Token-only utilities (e.g. `text-muted`, `bg-surface-muted`, `bg-chart-3`) are declared with `@theme inline` under names that are **not** already defined by `tokens.css` or Tailwind, e.g. `--color-ui-muted: var(--color-text-muted)` gives `text-ui-muted`. Never write a self-referencing variable.
- Category colours are the 13 `--chart-N` tokens, exposed as fixed classes `.cat-1` ... `.cat-13` (dot, pill and chart colour) in `frontend/app.css`. A category stores its palette index, never a hex value, so templates never need inline `style`.
- Build: `scripts/build_assets.py` runs `npm ci` (via `nodejs-wheel`), `npx @tailwindcss/cli -i frontend/app.css -o src/spend_tracker/web/static/css/app.css --minify`, and copies `htmx.org/dist/htmx.min.js` and `chart.js/dist/chart.umd.min.js` to `src/spend_tracker/web/static/vendor/`. Both outputs are git-ignored and produced by `factory/validate build`, by the Docker build and by the browser-test fixtures when missing. Versions are pinned in `package.json` / `package-lock.json`; licence notices for vendored files go in `THIRD_PARTY_NOTICES.md`.
- Hand-written JS lives in `src/spend_tracker/web/static/js/` (`app.js` for drawers, dialogs, currency-to-date-format prefill, toasts; `charts.js` builds Chart.js charts from a `data-chart` JSON attribute and reads colours from computed token values). No inline `<script>`, no `hx-on`, no `eval`; HTMX is configured with `<meta name="htmx-config" content='{"includeIndicatorStyles": false, "allowEval": false}'>`.
- System fonts only (`--font-sans`, `--font-mono`); no web fonts to ship.

**The design is binding.** `factory/standards/design-standard.md` is written from `factory/design/design.md` and names each screen's mockup. Where the PRD and a mockup disagree on behaviour or wording, the PRD wins and the mockup's visual style is kept (the standard lists each case). Where a mockup omits a PRD field (e.g. currency and date format on Create account), the field is added in the same form-field style.

**Screens check (D-041).** `[validate] screens` builds the assets and runs `tests/screens/`: one test per mockup, named exactly as `factory/design/screens/<name>.png`, rendering the page against a live server seeded with the mockups' fictional data (FRESHWAY SUPERMARKET, STREAMBOX.COM, user `owner`, AUD, `DD/MM/YYYY`, November 2026), light colour scheme, viewport 1440 wide (390 for `-phone` names), full-page screenshot saved to `factory/screens/<name>.png` (git-ignored). Screens whose feature isn't delivered yet are skipped as pending, like acceptance tests.

## Consequences

- One compiled stylesheet, served from `/static`, with no runtime Tailwind and no CDN, fits the CSP.
- Changing a token in `frontend/tokens.css` restyles light and dark mode everywhere at once.
- The asset build needs the npm registry once per lockfile change; CI and Docker cache `node_modules`.
- Chart colours and category colours are guaranteed identical because both come from `--chart-N`.

## Amendment (increment 5, favicon)

Added by RUN-2026-12-24-PROJECT-ARCHREV.

- Committed files in `web/static/icons/`: `favicon.svg` (the brand mark: the white `brand` symbol of `macros/icons.html` on the accent rounded square), `favicon.ico` (16 and 32 px) and `apple-touch-icon.png` (180 px). `base.html` links all three, so every templated page has them; `/static` needs no login and no account.
- An SVG file cannot read the tokens, so it holds the light accent and white as literal values: the one exception to "colours only from tokens", with the amber badge.
- `scripts/make_icons.py` makes the ICO and PNG from the SVG with the Playwright browser already used by the screens check (the ICO wraps PNG images, written with the standard library). It is run by hand when the mark changes, not by `build`; its outputs are committed, so Docker and the Proxmox install need no extra step. No new dependency.

## Alternatives Considered

- **Tailwind Play CDN / `@tailwindcss/browser`:** runtime script, CDN, breaks the CSP. Rejected.
- **daisyUI's prebuilt full CSS without Tailwind:** no utilities, larger file, ignores the PRD's Tailwind. Rejected.
- **Two daisyUI themes (light + dark) with duplicated values:** duplicates `tokens.css`. Rejected for one theme over token variables.
- **Committing compiled CSS:** drifts from sources and causes merge noise. Rejected; the build is cheap.
- **A Node stage only in Docker:** would leave local development and the screens check without CSS. Rejected (Node comes from `nodejs-wheel` everywhere).
