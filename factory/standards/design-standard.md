---
name: design-standard
description: Spend Tracker's UI (the binding design in factory/design/, tokens, daisyUI/Tailwind usage, components, layout, states), HTTP route and form conventions, data model and CLI surface; use when building or changing any page, template, route, table or command.
---

# Design standard: Spend Tracker

Decisions: ADR-005 (styling, binding design), ADR-006 (CSP), ADR-004 (data model). Visual target: the PNGs in `factory/design/screens/` (desktop 1440 px, phone 390 px). Read the PNG for the screen you are building before you start, and compare your result with `factory/validate screens` output in `factory/screens/`.

This project has four design kinds: **UI** (main), **HTTP routes and forms**, **data model**, **CLI**.

## 1. UI

### Styling layer

- Tailwind 4 utilities + daisyUI 5 components, compiled from `frontend/app.css`. Colours, type sizes, radii, shadows and spacing come **only** from `frontend/tokens.css` (verbatim copy of `factory/design/tokens.css`) through the `spendtracker` daisyUI theme and `@theme inline` aliases. No hex values, no Tailwind palette colours (`bg-teal-700`, `text-gray-500`) in templates.
- Use daisyUI components for structure (`btn`, `card`, `table`, `badge`, `input`, `select`, `textarea`, `checkbox`, `modal`/`<dialog>`, `drawer`, `alert`, `toast`, `menu`, `tabs`, `progress`, `join`) and adjust them with token-backed utilities until they match the mockup. Repeated combinations become a Jinja macro in `templates/macros/` (`button`, `card`, `stat_card`, `category_tag`, `tag`, `reason_chip`, `field`, `select_category`, `empty_state`, `month_picker`, `drawer`, `confirm_dialog`, `money`), not copied class strings.
- Mapping of tokens to roles: primary = `--color-accent` (teal); base-100 = `--color-surface`; base-200 = `--color-bg`; base-300 = `--color-border`; success = `--color-positive`; warning = `--color-warning`; error = `--color-danger`; info = `--color-info`.
- Category colours: classes `.cat-1` ... `.cat-13` from `--chart-1` ... `--chart-13`; default categories take indexes 1 to 13 in PRD order (Other = 13). A new category is pre-assigned the first unused index, else cycles. Always show a category with its colour dot/pill, everywhere (tables, selects, charts, legends).
- **Dark mode** follows the system only (`prefers-color-scheme`), through the token swap; no toggle. Never hard-code a colour (exception: white text on the amber nav badge).
- Fonts: system stack `--font-sans`; descriptions exactly as printed in `--font-mono`. Numbers use `tabular-nums`.
- CSP: no inline `<script>`, no `style=` attributes, no `hx-on`. Dynamic widths (progress bars, merchant bars) are set by `static/js/app.js` from `data-percent`. Charts are built by `static/js/charts.js` from a `data-chart` JSON attribute and read colours from computed `--chart-N` values.

### Shared frame (all logged-in pages)

- Left sidebar `--sidebar-width` (232 px): brand (teal square icon + "Spend Tracker"), nav: Dashboard, Transactions, Import, Review (+ amber count badge, hidden at 0, `aria-label="Review, 4 to review"`), Insights, Categories & Rules, Settings; active item = accent-soft background + accent text. Footer: "Signed in as **owner**", Log out (POST form with CSRF), `Spend Tracker vX.Y.Z`.
- 768 to 1023 px: sidebar collapses to 64 px icons only; two-column grids become one column.
- Under 768 px: sticky 56 px top bar (brand, Review icon with badge, menu button opening the nav as a drawer); single column; tables become lists; version at the bottom of the page; touch targets at least 44 x 44 px.
- Page header: title (`--text-2xl`, bold) with a one-line muted subtitle where the mockup has one; month picker on the right for Dashboard, Transactions, Insights.
- Content max widths: 1200 px (Dashboard, Transactions, Insights, Categories & Rules), 960 px (Review, Import), 760 px (Settings), auth cards 400 to 440 px centred. Page padding 32 x 40 px desktop, 16 px phone. Card gaps 24 px desktop, 16 px phone. Spacing on the 4 px scale only.

### Components (from `factory/design/design.md`)

- **Buttons**: primary (teal fill, one per view), secondary (outline: alternatives and Cancel), ghost (text links like "View all transactions ->"). 36 px high on desktop; 40 to 44 px on phones and auth pages. Destructive actions are a secondary button with danger text inside a confirm dialog. HTMX requests show a small spinner in the triggering button and disable it (`hx-indicator`, `hx-disabled-elt="this"`).
- **Card**: surface, 1 px border, `--radius-lg`, `--shadow-sm`, padding 20 to 24 px; head = title left, context (month, link) right.
- **Stat card**: label, big number (`--text-3xl` total, `--text-2xl` others), delta chip: spend up = amber chip with ▲, spend down = green chip with ▼.
- **Table**: uppercase 12 px headers, 1 px row dividers, amounts right-aligned with tabular figures. Repayment rows muted, tagged "Repayment · not counted". Over-budget rows have an amber-soft background.
- **Category tag**: pill with the category colour dot. **Tags** (small, square): Refund (green), To review (amber), Repayment (grey), Edited (info).
- **Reason chip**: amber pill with icon, one per flag reason, PRD wording (`Couldn't categorise`, `3× your usual Groceries spend`, `Recurring payment increased 12%`, `First payment to this merchant, over $150`).
- **Form field**: label above, 36 to 44 px input, 1 px `--color-border-strong`, focus = accent border + `--focus-ring`; hint 12 px below; error hint in `--color-danger`, PRD wording. Selects use the same box with a chevron; category selects show the colour dot.
- **Rule offer**: accent-soft panel with a checked checkbox and the merchant name/keyword in mono; appears only after the category is changed (see conflicts below for wording).
- **Alerts**: error (danger-soft, failures only), warning callout (amber, "needs review"), success hero/toast (green). Toasts sit at the top of the content, fade after 8 s, and have Undo where the action can be undone.
- **Empty state**: centred icon in a soft circle, title, one sentence, one button.
- **Month picker**: `‹ Month YYYY ›` segmented control; next disabled on the latest month with data; the selected month carries between Dashboard, Transactions and Insights (`?month=2026-11`).
- **Progress bar** (budgets): 8 px track; teal under budget, amber over (capped at 100 % width) with the words "over budget".
- **Drawer**: right side, 480 px, scrim; full screen on phones; header with close, sticky footer Cancel / Save. Esc closes; focus returns to the row that opened it.
- **Charts** (Chart.js): doughnut with total and "N categories" in the centre (negative category totals are excluded from the doughnut and shown in the table); 12-month stacked bars by category with the selected month outlined; legend shows the top 5 categories + "All other categories". Each chart has the category table or a visually hidden table as its text equivalent; a muted skeleton shows until drawn; "No spending in this month" when empty.

### Formatting

- Amounts through the `money` filter only: the user's currency symbol and position, English separators, currency decimals (`$1,234.56`, `€1,234.56`, `¥1,235`). Negatives use the real minus sign: `−$15.00`. Refunds are green with a minus sign and a Refund tag; credits in the import preview show `CR`.
- Dates through the `date` filter only, in the user's date format.
- Percentages: one decimal in the category table (`24.7%`), whole numbers in insights and reasons (`12%`).

### Screens and their mockups

| Screen | Route | Mockup |
|---|---|---|
| Create account | `/setup` | `screens/create-account.png` |
| Log in | `/login` | `screens/login.png` |
| Forgot password help | `/login/forgot` | (no mockup: auth card like login, the command in a mono code block) |
| Dashboard | `/dashboard` | `screens/dashboard.png`, `screens/dashboard-empty.png`, `screens/dashboard-phone.png` |
| Transactions | `/transactions` | `screens/transactions.png`, `screens/transactions-phone.png` |
| Edit transaction drawer | `/transactions/{id}/edit` (HTMX) | `screens/transaction-edit.png` |
| Import: upload | `/import` | `screens/import-upload.png` |
| Import: preview | `/import/preview/{id}` | `screens/import-preview.png` |
| Import: error | `/import` (after upload) | `screens/import-error.png` |
| Import: done | `/import/done/{batch_id}` | `screens/import-done.png` |
| Import history | `/import/history` | (no mockup: Transactions table style) |
| Review | `/review` | `screens/review.png`, `screens/review-empty.png`, `screens/review-phone.png` |
| Insights | `/insights` | `screens/insights.png`, `screens/insights-phone.png` |
| Categories & Rules | `/categories` | `screens/categories.png` |
| Settings | `/settings` | `screens/settings.png` |

States per screen are listed in `factory/design/design.md` ("State shown / other states"); build every listed state.

### Where the PRD and the mockups differ (PRD wins on behaviour and words; keep the mockup's look)

- **Create account and Settings** lack the PRD's Currency (`AUD - Australian dollar`, AUD pre-selected) and Date format fields: add them as form fields in the same style (Create account: after Confirm password; Settings: a "Display" card above Export with a Save button). Prefill rule lives in `static/js/app.js`.
- **Rule offer wording**: the PRD creates a learned rule from the **merchant name** automatically with a "Just this once" opt-out. Render the panel as: checked checkbox "Always categorise `<MERCHANT NAME>` as **Category**" with the merchant name pre-filled in an editable mono input; unchecking it means "Just this once". Unchanged value = merchant rule; edited value = keyword rule.
- **Categories & Rules**: rules column header "Merchant or keyword"; also list merchant aliases and allow turning starter rules off; rename/colour edit and drag-and-drop reorder as in the PRD. Delete uses the PRD dialog: `Move 42 transactions and 3 rules from "Fun & Entertainment" to: [Other ▾]`. Other's disabled delete/rename buttons show `Other is used for transactions that don't match a rule`.
- **Insights**: add the PRD's ranked recommendation list (each with what was found, linked transactions, estimated annual saving, "Not relevant") with the total potential saving at the top, above the mockup's sections; "Suggest budgets" button on the Budgets card. Under 3 months of data show `Import at least 3 months of statements for recommendations`.
- **Import preview**: add the column-check panel (date column used, balance column found, credit notation; "Use the other date column", "There is no balance column") and the totals mismatch warning (amber callout) inside each file section.
- **Transaction edit**: date, amount, type, merchant name, category, note are editable; description read-only; `Edited` marker with original values and "Revert to original"; merchant rename asks the PRD's Yes / Just this transaction question in a confirm dialog; Delete with confirmation.
- **Milestone 1**: the dashboard's review callout, Review nav badge, budgets stat card and top-3 recommendations appear with Features 5 and 7 (milestone 2). Until then the Budgets stat slot shows "Transactions" count.

### Accessibility and motion

- Every interactive element shows `--focus-ring` on `:focus-visible`; everything is reachable by Tab; Esc closes drawers and dialogs.
- Colour is never the only signal (over budget says "over budget", refunds have a tag and minus sign, flags have text reasons). Text contrast at least 4.5:1 in both themes.
- Motion: 150 ms ease-out hovers, 200 ms drawer slide, none under `prefers-reduced-motion`. HTMX swaps don't animate.

## 2. HTTP routes and forms

- Server-rendered pages; HTMX for partial updates (drawers, row updates, inline budget save on blur, review cards). Partials return `_<thing>.html` fragments when `HX-Request` is set, full pages otherwise, so every action also works as a plain form post.
- Pages GET; changes POST with CSRF (`csrf_token` hidden field, `X-CSRF-Token` header for HTMX). Successful form posts redirect (303) to a GET page (post/redirect/get); HTMX posts return the updated fragment and may set `HX-Trigger` for toasts and badge counts.
- JSON endpoints only where JS needs them (none required now: chart data is embedded in `data-chart`). Health check `GET /healthz` (unauthenticated, returns `ok`, no data).
- Query parameters: `month=YYYY-MM`, `category=<id>`, `type=purchase|refund|repayment`, `q=<search>`, `page=<n>` (50 per page).
- Downloads: `GET /settings/export.csv` with `Content-Disposition: attachment; filename="spend-tracker-transactions.csv"`.

## 3. Data model

- Tables and columns per ADR-004. Original vs effective transaction columns; integer `*_minor` money; `DATE` dates; UTC timestamps.
- Names: singular snake_case tables (`transaction`, `learned_rule`), `id` integer primary keys, `<table>_id` foreign keys with explicit `ondelete`.
- Every change is an Alembic revision with a descriptive message; data migrations are written by hand inside the revision and are reversible where possible.

## 4. CLI

- One console script `spend-tracker` with subcommands:
  - `serve [--host 127.0.0.1] [--port 7736]`: run migrations, start uvicorn.
  - `migrate`: run migrations only.
  - `reset-password [--username]`: prompt twice with `getpass` (not echoed), validate (PRD messages), set the hash, clear lockout, delete all sessions, print `Password reset. All sessions have been logged out.`; with `--username`, first print `Username: <name>`. Exit code 0 on success, 1 on validation error, 2 on usage error. No account: `No account exists yet. Open the app in a browser to create one.` exit 1.
- Messages go to stdout, errors to stderr; never print transaction data.

## 5. Hooks and test ids added in M1 (the `Site` driver and browser tests read these)

- **Templates:** partials of a page live beside it as `_<thing>.html` and are included once per item (`imports/_file_section.html`); shared pieces are macros in `templates/macros/` (`tags.html`: `file_badge`, `pill`, `tx_type_tag`, `stat_card`, `category_tag`, `refund_tag`, `repayment_tag`; `alert.html`: `error_alert`, `error_panel`, `success_alert` with `role="status"`; `drawer.html`; `category_select.html`; `confirm_dialog.html` (with `inline=`); `palette.html`; `month_picker`; `empty_state`; `field.html`). `auth.html` has a `card_width` block; `base.html` has a `{% block scripts %}` for page-specific `<script src defer>`. The `download` icon is in `macros/icons.html`.
- **`data-testid` values:**
  - Import: `tx-row`, `description`, `merchant`, `kind`, `category`, `amount`, `date-column`, `unreadable-line`, `file-name`, `file-section`, `spend-added`, `duplicate-row`, `warning`.
  - Transactions: `tx-row` (with `data-id`, `data-kind`), `edited`, `note`, `summary`, `range`, `month-picker`, `month-label`, `month-prev`, `month-next`, `original`, `transaction-delete`, `delete-description`.
  - Dashboard: `total`, `category-row`, `category-name`, `category-spend`, `merchant-row`, `merchant-name`, `merchant-spend`, `dashboard-tx-row` (deliberately not `tx-row`), `change-chip`, `dashboard-tx-count`.
  - Categories and rules: `category-row`, `category-name`, `category-count` (with `data-colour="cat-N"`), `category-edit`, `category-delete`, `category-reason`, `rule-row`, `rule-keyword`, `rule-category`, `rule-source`, `rule-matches`, `rule-edit`, `rule-delete`, `rule-toggle`, `rule-question`, `alias-row`, `alias-from`, `alias-to`, `alias-delete`, `alias-empty`, `edit-description`, `edit-amount`, `edited` (in the edit form).
  - History and settings: `import-row` (with `data-import-id`), `import-file`, `imported-count`, `duplicate-count`, `import-delete`, `delete-import-question`, `delete-import-file`, `export-csv`, `version`, `database-summary`.
- **Data attributes and hooks read by `static/js/app.js` / `charts.js`:**
  - Upload form: `data-upload-form`, `data-file-input`, `data-drop-zone`, `data-file-list`, `data-file-count`, `data-submit-button`, `data-upload-actions`, `data-remove-file`.
  - Auth forms: `data-currency-select`, `data-date-format-select`, `data-date-format-flag`, `data-password-input`, `data-password-hint`, `data-hint-icon`, `data-hint-text`, `data-date-format` (on currency options).
  - Charts and lists: `[data-chart]` (JSON), `[data-chart-ready]`, `[data-percent]`, `[data-expandable]`, `[data-expand-toggle]`, `[data-expand-label]` (with `data-more` and `data-less`).
  - Drawers and dialogs: `[data-drawer]`, `[data-drawer-open]`, `[data-drawer-close]`, `#drawer`, `#dialog`, `[data-modal]`, `[data-dialog-open]`, `[data-dialog-close]`, `[data-edit-form]`, `[data-category-select]` (`data-original-value`, `data-original-name`), `[data-category-dot]`, `[data-category-was]`, `[data-rule-offer]`, `[data-offer-category]`.
  - Reorder and ids: `data-category-id`, `data-rule-id`, `data-rule-key`, `data-reorder-list`, `data-reorder-form`, `data-drag-handle`.
  - `[data-autosubmit]` on a `<select>` submits its form on change.
- **Pagination:** `rel="next"` and `rel="prev"` belong to pagination links only (the driver follows `rel="next"`).
- **Fragments:** the dashboard transactions card is swapped when `HX-Target: dashboard-transactions`.
- **Form fields:** edit drawer `category_id`, `note`, `note_included`, `remember_rule`, `rule_keyword`, `next`; password forms `current_password`, `new_password`, `confirm_new_password`; import correction `preview_id`, `file_index`, `correction` (`swap_date` or `no_balance`). Success banners use the whitelisted `?saved=display` and `?saved=password`.
- **Routes added:** `/import/correct`, `/import/history`, `/import/history/{batch_id}/delete`, `/transactions/{id}/revert`, `/transactions/{id}/delete`, `/categories/aliases/{id}/delete`, `/settings/export.csv`. Query parameters of `/transactions`: `month` (`YYYY-MM` or `all`), `q`, `category`, `type`, `page`.
- **Tailwind:** the token file overrides Tailwind's type scale, so `text-sm` is 13 px and `text-2xl` 28 px; the 16 px token size is written `text-(length:--text-md)`.

## 6. Hooks and test ids added in M2

- **Review:** `review-card` (with `data-id`), `review-reason` (with `data-code`), `review-count`, `to-review-count`, `flag-card`, `flag-line`, `nothing-unusual`, `review-callout`, `review-callout-text`, `mark-reviewed`, `reload-note`. Element ids `#review-list`, `#review-card-{id}`, `category-{id}`, `note-{id}`; a hidden `sr-only` span with `data-testid="category"` carries a card's saved category name.
- **Review group card (ADR-009):** `review-group` (id `review-group-<key hash>`), `merchant`, `group-count`, `group-total`, `review-group-row` (with `data-id`) holding `description`, `amount`, `kind`, `category` and `review-reason`; form field `transaction_ids`. It looks like the single card, and its rows stack on phones.
- **Toasts:** `toast`, `toast-detail`, `toast-error`; hooks `data-toast`, `data-toast-undo`, region `#toasts`. The `category_select` macro takes an optional `field_id`.
- **Insights:** `recommendation`, `recommendation-title`, `recommendation-saving`, `insights-total`, `insights-section-empty`, `insights-history-note`, `above-usual`, `subscription-row`, `subscription-merchant`, `subscription-category`, `subscription-monthly`, `subscription-annual`, `subscription-new`, `subscription-rise`, `subscriptions-total`, `recurring-empty`, `price-rise-row`, `price-rises-empty`, `dismiss-recommendation`.
- **Dashboard:** `dashboard-recommendation`, `dashboard-recommendation-saving`, `dashboard-recommendations-empty`.
- **Budgets:** `budget-input`, `budget-row`, `budget-name`, `budget-over`, `budget-left`, `budgets-summary`, `budgets-empty`, `category-budget`, `transaction-count`, `suggest-budgets`, `suggest-form`, `budget-suggestion`, `budget-suggestion-category`, `budget-suggestion-amount`, `budget-suggestions-empty`.
- **Import preview:** `correction-notice`.

## 7. Increment 5 (ADR-012, ADR-013; these override earlier sections)

- **Review** has no pages: `review-more` (id `#review-more`, the only `rel="next"` on the page, test id `review-pager` and its range are gone), `data-card-key` on every card, `review-delete` and `review-delete-all` buttons, a hidden `reload-note`. Loading shows a spinner; failure shows `Couldn't load more` and **Try again**.
- **Timeframe picker** (Transactions only): test id `timeframe-picker`, a segmented row of links Week, Month, Year, All time, Custom range that wraps or scrolls on phones, the current one marked `aria-current`. Week, Month and Year keep the `‹ label ›` control with test ids `month-picker`, `month-label`, `month-prev`, `month-next`; its arrow labels name the unit. All time shows the label only; Custom range shows From and To date inputs and a button.
- **Rows:** `row-select`, `row-delete` (next to the pencil, at least 44 x 44 px on phones, above the card's tap area), `select-all`, `bulk-bar`, `bulk-count`, `bulk-select-matching`. The bar is a surface card above the table: count, category select, Apply (primary), Delete (secondary, danger text), Clear (ghost).
- **Hooks in `app.js`:** `[data-bulk-form]`, `[data-select-all]`, `[data-select-row]`, `[data-bulk-bar]`.
- **Favicon:** `static/icons/` (ADR-005 amendment) holds literal accent and white values.
- These controls have no mockup: use the existing buttons, inputs, checkboxes and cards, in light and dark.

## 8. Increment 6 (ADR-014; these override earlier sections and the mockups)

- **Navigation** (eight items): Reporting sits between Review and Insights, with its own icon in `macros/icons.html`.
- **Dashboard** has no "Spend over time" panel. `See more in Reporting` is a ghost link beside the "Spend by category" heading.
- **Reporting** (`/reporting`, 1200 px, no mockup: existing cards, tables, stat card, tags and empty state; screen names `reporting.png` and `reporting-phone.png`): header with title, the `timeframe_picker` macro and the category select (`data-autosubmit`); then total and change; "Spend over time" (full width, with legend); Breakdown (doughnut and table); Top merchants; Changes in regular spending (ADR-016); Biggest purchases; `See all transactions`. One column under 1024 px; tables become lists on phones.
- **Bar labels:** day number (month view), weekday and day (week), day and month (custom), `Mon` with the year when the bars span more than one (months), `2026` (years). No selected-bar outline.
- **Reporting test ids:** the picker's ids as in section 7; `report-total`, `report-change`, `report-no-comparison`, `report-empty`, `category-filter`, `over-time-table`, `breakdown-row`, `breakdown-name`, `breakdown-spend`, `breakdown-share`, `breakdown-change`, `report-merchant-row`, `report-merchant-name`, `report-merchant-spend`, `report-merchant-count`, `report-transaction-row`, `mover-up-row`, `mover-down-row`, `mover-name`, `mover-before`, `mover-now`, `mover-change`, `mover-none` (the `No changes in your regular spending` message; there is no `New` tag in this panel), `biggest-row`, `see-all-transactions`.
- **Insights category increase:** inside the `recommendation` element, after its detail: the months side by side, the merchant rows, then `See in Reporting`. Test ids `insight-month`, `insight-merchant-row`, `insight-merchant-name`, `insight-merchant-spend`, `insight-merchant-increase`, `insight-merchant-new`, `see-in-reporting`. Its added wording must not contain "recurring", "went up" or another rule's title text (acceptance tests find recommendations by text).
