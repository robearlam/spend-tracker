# Spend Tracker: design

The design for Spend Tracker: tokens in `tokens.css`, one mockup per screen in `screens/` (HTML plus a rendered PNG). Desktop is 1440 px wide; `-phone` screens are 390 px wide.

All content in the mockups is fictional (merchants such as FRESHWAY SUPERMARKET and STREAMBOX.COM, the username `owner`). This design ships in a public repository: keep it that way in templates, fixtures, seed data and screenshots. No real merchant, bank or personal names.

## Implementation notes

- Stack: Jinja2 templates + HTMX, styled with Tailwind + daisyUI. Map `tokens.css` onto a custom daisyUI theme (light and dark) and Tailwind `theme.extend`, so components use the token values and not daisyUI defaults. Keep `tokens.css` as the single source of values.
- Charts are drawn with Chart.js in the app. The mockups use SVG/CSS only to show the target look: the same colours (`--chart-1` to `--chart-13`, one per category in the default category order), doughnut with a total in the centre, stacked bars with the selected month outlined.
- Fonts: system font stack (`--font-sans`). Merchant descriptions are shown exactly as printed on the statement, in `--font-mono`.
- Amounts: `$1,234.56`, tabular numbers, right-aligned in tables. Dates `DD/MM/YYYY`.

## Screens

Shared frame: left sidebar (`--sidebar-width`) with brand, nav (Dashboard, Transactions, Import, Review + amber count badge, Insights, Categories & Rules, Settings), and footer with "Signed in as owner", Log out, and `Spend Tracker vX.Y.Z`. On phones the sidebar becomes a sticky 56 px top bar with brand, a Review icon with the count badge, and a menu button that opens the same nav as a drawer. The version shows at the bottom of each phone page.

| Screen | PNG | Feature | State shown / other states |
|---|---|---|---|
| Create account | `screens/create-account.png` | 1 | Filling in, password length OK. Errors (under 12 characters, passwords don't match) show as red hint text under the field. |
| Log in | `screens/login.png` | 1 | Error `Invalid username or password`. Lockout uses the same alert: `Too many failed attempts. Try again in 15 minutes.` Normal state has no alert. |
| Dashboard | `screens/dashboard.png` | 6, 7 (budgets), 5 (count) | Month with data, items to review, one category over budget. The review callout is hidden when the count is 0; the Budgets stat says "No budgets set" with a link to Categories & Rules when none exist. |
| Dashboard, no data | `screens/dashboard-empty.png` | 6 | Empty: no transactions at all. A month with no transactions (but data elsewhere) shows the cards with `$0.00` and "No spending in this month" in the charts. |
| Dashboard, phone | `screens/dashboard-phone.png` | 6 | Single column; category list shows top 5 with "Show all"; merchants top 5 with "Show top 10". |
| Transactions | `screens/transactions.png` | 4, 6 | Month list with search, category filter, type filter (All / Purchases / Refunds / Repayments), pagination. Row hover shows the edit affordance. No matches: "No transactions match" + Clear filters. |
| Edit transaction | `screens/transaction-edit.png` | 4, 5 | Side drawer after changing the category: the rule offer appears only when the category is changed; keyword is pre-filled with the description minus trailing numbers/store codes and is editable. |
| Transactions, phone | `screens/transactions-phone.png` | 4, 6 | Grouped by day; filter chips; tapping a row opens the edit drawer as a full-screen sheet. |
| Import: upload | `screens/import-upload.png` | 2 | Files chosen, ready to read. While reading, the button shows a spinner and "Reading 2 statements…"; the drop zone is disabled. |
| Import: preview | `screens/import-preview.png` | 2, 3 | Per-file sections: to import, duplicates skipped, lines it couldn't read. A file with nothing new is collapsed. Sticky action bar with Cancel / Import N. If there is nothing to import the primary button is disabled and reads "Nothing to import". |
| Import: error | `screens/import-error.png` | 2 | `Couldn't read any transactions from this PDF`, nothing saved. With several files, unreadable files get this message inside their own section on the preview and the rest can still be imported. |
| Import: done | `screens/import-done.png` | 2, 4, 5 | Success summary, flagged count with Review now, spend added per month. If nothing was flagged the flag card is replaced by "Nothing unusual" (green tick). |
| Review | `screens/review.png` | 5, 4 | Flagged items with reasons; first item shows a changed category with the rule offer and a typed note; toast with Undo after marking one reviewed. |
| Review, all caught up | `screens/review-empty.png` | 5 | Empty: nothing to review. |
| Review, phone | `screens/review-phone.png` | 5 | Stacked cards, full-width controls, 44 px touch targets. |
| Insights | `screens/insights.png` | 7 | Categories >20% above average, budgets, recurring payments with monthly and yearly totals, price rises. Each section with nothing to show says so in one muted line (e.g. "No categories are above their usual this month."). |
| Insights, phone | `screens/insights-phone.png` | 7 | Single column; recurring payments as a list with totals on top. |
| Categories & Rules | `screens/categories.png` | 4, 7 (budgets) | Categories with optional monthly budget (inline edit, saves on blur), rename, delete (confirm dialog: "Delete Shopping? Its 214 transactions move to Other."). Other cannot be deleted. Rules list with search, source (Starter / Yours), match count; the newest rule is highlighted. |
| Settings | `screens/settings.png` | 1, 9, NFR | Version, CSV export, change password, session/log out. |

## Components

- **Button**: primary (teal fill, one per view, the main action), secondary (outline: alternatives and Cancel), ghost (text links like "View all"). Height 36 px desktop, 40–44 px on phones and auth pages. Destructive actions (delete category/rule) use a secondary button with danger text inside a confirm dialog.
- **Card**: surface, 1 px border, `--radius-lg`, `--shadow-sm`, padding 20–24 px. Card head = title left, context (month, link) right.
- **Stat card**: label, big number (`--text-3xl` for the total, `--text-2xl` for others), delta chip. Spend up = amber chip ▲, spend down = green chip ▼.
- **Table**: uppercase 12 px headers, 1 px row dividers, numbers right-aligned with tabular figures. Repayment rows are muted and tagged "Repayment · not counted". Over-budget rows have an amber background.
- **Category tag**: pill with the category's chart colour dot. Always use the category's chart colour for that category, everywhere.
- **Tags** (small, square): Refund (green), To review (amber), Repayment (grey).
- **Reason chip** (review): amber pill with icon; one per flag reason, wording from the PRD (`Couldn't categorise`, `3× your usual Groceries spend`, `Recurring payment increased 12%`, `First payment to this merchant, over $150`).
- **Form fields**: label above, 36–44 px input, 1 px `--color-border-strong`, focus = accent border + `--focus-ring`. Hint text 12 px below; error hint in `--color-danger`.
- **Select**: same box as input with a chevron. Category selects show the colour dot.
- **Rule offer**: accent-soft panel with a checked checkbox and the keyword in mono; appears only after the category changes.
- **Alerts**: error (danger-soft, for failures only), warning callout (amber, for "needs review"), success hero/toast (green). Toasts sit at the top of the content and have Undo where the action can be undone.
- **Empty state**: centred icon in a soft circle, title, one sentence, one button.
- **Month picker**: ‹ Month YYYY › segmented control; next is disabled on the latest month with data. Shared by Dashboard, Transactions and Insights, and the selected month carries between them.
- **Badge count**: amber pill on Review in the nav; hidden when 0.
- **Progress bar** (budgets): 8 px track; teal under budget, amber when over (capped at 100% width).
- **Drawer**: right side, 480 px, scrim behind; full screen on phones. Header with close, sticky footer with Cancel / Save.

## Layout rules

- Spacing on a 4 px scale (`--space-*`). Gaps between cards: 24 px desktop, 16 px phone. Page padding: 32 × 40 px desktop, 16 px phone.
- Content max widths: 1200 px (`--content-max`) for Dashboard, Transactions, Insights, Categories; 960 px for Review and Import; 760 px for Settings; auth cards 400–440 px centred.
- Dashboard grid: 4 stat cards in a row; then category (7/12) + top merchants (5/12); then spend over time full width; then transactions full width.
- Breakpoints: ≥1024 px sidebar layout; 768–1023 px sidebar collapses to icons only (64 px) and two-column grids become one column; <768 px phone layout (top bar + drawer, single column, tables become lists).
- Phone touch targets at least 44 × 44 px.

## Beyond the mockups

- **Dark mode** follows the system (`prefers-color-scheme`); all colours come from tokens, so no component hard-codes a colour (exception: white text on the amber badge).
- **Focus**: every interactive element shows `--focus-ring` on keyboard focus (`:focus-visible`). The month picker arrows, table row edit buttons and drawer close are all reachable by Tab. Esc closes drawers and dialogs, and focus returns to the row that opened it.
- **Accessibility**: colour is never the only signal: amounts over budget say "over budget", refunds carry a "Refund" tag and a minus sign, flags have text reasons. Charts have a visually hidden table or the visible category table as their text equivalent. Text contrast ≥ 4.5:1 in both themes. The nav badge has an accessible label ("Review, 4 to review").
- **Motion**: minimal. 150 ms ease-out for hover/background changes, 200 ms slide for the drawer, toast fades out after 8 s. HTMX swaps don't animate. Respect `prefers-reduced-motion` (no slide, no fade).
- **Loading**: HTMX requests show a small spinner in the triggering button and disable it; charts show a muted skeleton block of the same size until loaded.
- **Numbers**: percentages to one decimal place in the category table, whole percentages in insights and reasons. Negative amounts use a real minus sign (−$15.00).

## Design decisions to confirm in the PRD

- Your own rules are checked before the starter rules (shown on Categories & Rules).
- Lockout message wording: `Too many failed attempts. Try again in 15 minutes.`
- The Transactions type filter (All / Purchases / Refunds / Repayments) and the "To review" filter chip on phones.
