# Change PRD — Spend Tracker: Versioned static files and regular spending

## Goal

Stop an upgrade leaving the browser with the previous version's scripts and styles. After the last upgrade the Reporting page's "Spend over time" chart drew no bars and its Breakdown and Top merchants panels were laid out wrongly, until a hard reload. Also change the "What changed" panel so it shows changes in regular spending (the merchants the user buys from again and again, such as a supermarket) and leaves out one-off purchases, which today fill the list.

## Changes to Existing Features

The examples use the data from the Reporting PRD (006), imported into an empty database for an AUD, `DD/MM/YYYY` user:

- `WOOLWORTHS 1234 SYDNEY` (Groceries): $200.00 on the 5th of August, September, October and November 2026.
- `EXAMPLE DINER` (Eating Out & Takeaway): $100.00 on the 10th of August, September and October 2026, and $220.00 on 10/11/2026.
- `EXAMPLE CAFE` (Eating Out & Takeaway): $50.00 on the 12th of August, September and October 2026, and $60.00 on 12/11/2026.
- `EXAMPLE BISTRO` (Eating Out & Takeaway): $80.00 on 20/11/2026 only.

### 1. Static files: a new version is never mixed with the previous version's files

**Today:** every page links its static files at fixed addresses: `/static/css/app.css`, `/static/js/app.js`, `/static/js/charts.js`, `/static/vendor/htmx.min.js`, `/static/vendor/chart.umd.min.js` and the icons. The addresses are the same in every version, so after an upgrade a browser can keep using the copies it saved from the version before. That is what happened with the last version (confirmed: a hard reload fixed it): on Reporting, the "Spend over time" chart showed its legend and axes but no bars (the previous `charts.js` doesn't read the new chart data), and the Breakdown and Top merchants panels were misaligned and wider than their borders (the previous `app.css` lacks the new classes).

**New:** every reference to a static file carries the running version as a query parameter, `?v=<version>`, so its address changes with each version and the browser fetches the new file.

- The version is the one the footer and Settings already show (`app_version`), URL-encoded: `0.3.0` gives `/static/css/app.css?v=0.3.0`; a development version such as `0.2.2.dev22+gab3bb78` gives `?v=0.2.2.dev22%2Bgab3bb78`.
- It applies to every static reference in every template: stylesheets, scripts (the vendored ones included) and icons, on every page, the login and create-account pages included. (assumed) One helper builds these addresses, and a test fails if a template holds a `/static/` address that doesn't go through it.
- (assumed) An address a stylesheet or script builds itself (a `url(...)` in CSS, or a path in JavaScript) is covered too, if there is one.
- The files are served as before; the address without the parameter still works. The Content-Security-Policy and the other response headers don't change.
- Nothing visible changes on any page.

**How you'd know it works:**
- Run version `0.3.0` and open the Dashboard → the page's HTML links `/static/css/app.css?v=0.3.0`, `/static/js/app.js?v=0.3.0`, `/static/js/charts.js?v=0.3.0`, `/static/vendor/htmx.min.js?v=0.3.0` and `/static/vendor/chart.umd.min.js?v=0.3.0`, and each of those addresses answers 200 with the file.
- The same app run as `0.3.1` → the same links end `?v=0.3.1`.
- Version `0.2.2.dev22+gab3bb78` → the links end `?v=0.2.2.dev22%2Bgab3bb78`.
- The login page, Reporting and Settings → no `/static/` address in the HTML is without `?v=`.
- `/static/css/app.css` with no parameter → still 200.
- In a browser: open Reporting on Year, 2026 with the data above → the chart holds drawn bars above August to November (read from what is painted, or from the drawn bars' heights, not from the page's data), so a chart that draws no bars fails a test from now on.

### 2. Reporting: "What changed" shows regular spending only

**Today:** "What changed" lists the five merchants whose spend rose most and the five that fell most since the previous timeframe. Any merchant counts, so one-off purchases (a hotel, a tradesperson, a restaurant visited once) fill both lists: a one-off this timeframe is `New` and "up", and a one-off in the previous timeframe is "down".

**New:** only **regular merchants** are listed, so the panel answers "where did my usual spending change?".

- (assumed) A merchant is **regular** when it has at least one purchase in each of three or more different calendar months, within the 12 calendar months ending with the month the chosen timeframe ends in. Refunds don't count as purchases. Hidden transactions and repayments don't count, as everywhere else. The three months is a constant in `domain/thresholds.py`, with the 12.
- (assumed) Whether a merchant is regular is judged across all its purchases, whatever category is chosen. The amounts shown are still for the chosen timeframe and category, as today.
- A merchant that isn't regular is never listed, however much it rose or fell.
- A regular merchant with no spend in the chosen timeframe is listed as fallen (the user stopped going). A regular merchant with no spend in the previous timeframe is listed as risen.
- The `New` marker is removed: a merchant with three months of purchases isn't new.
- (assumed) The heading becomes `Changes in regular spending`, still followed by `from <previous timeframe>`. The columns stay `Spending up` and `Spending down`, with up to five merchants each, largest change first, with both amounts.
- (assumed) When there is something to compare but no regular merchant changed, the panel shows `No changes in your regular spending` instead of the two lists. It is still not shown at all when there is nothing to compare.
- "Biggest purchases" is unchanged, and is where one-off purchases show up.
- The Insights page is unchanged, including "Biggest risers" and the merchants behind a category increase.

**How you'd know it works:**
- Month, November 2026, all categories → `Changes in regular spending` lists `EXAMPLE DINER` up $120.00 ($100.00 to $220.00) and `EXAMPLE CAFE` up $10.00 ($50.00 to $60.00). `EXAMPLE BISTRO` isn't listed (one month only), nor is `WOOLWORTHS` (regular, no change). Nothing fell. No row is marked `New`.
- Add `EXAMPLE HOTEL` (Travel & Holidays) $900.00 on 15/10/2026 only → November 2026 still lists only the diner and the cafe: the hotel isn't under `Spending down`.
- Month, December 2026, with no December transactions for the diner and one `WOOLWORTHS` purchase of $150.00 on 05/12/2026 → `Spending down` lists `EXAMPLE DINER` down $220.00 ($220.00 to $0.00), `EXAMPLE CAFE` down $60.00 and `WOOLWORTHS` down $50.00 ($200.00 to $150.00).
- Month, September 2026 → the panel shows `No changes in your regular spending`: by September the diner, the cafe and Woolworths each have purchases in only two months (August and September).
- Month, October 2026 → the diner, the cafe and Woolworths are regular (August, September, October) but none changed from September → `No changes in your regular spending`.
- Week, 09/11/2026 – 15/11/2026 → `Spending up` lists `EXAMPLE DINER` up $220.00 ($0.00 to $220.00) and `EXAMPLE CAFE` up $60.00, with no `New` marker. `Spending down` lists `WOOLWORTHS` down $200.00 ($200.00 to $0.00).
- Year, 2026 → the panel isn't shown (no earlier data to compare), as today.

### Acceptance tests affected

- **AT-177** (What changed lists the merchants that rose) must change: it expects `EXAMPLE BISTRO` up $80.00 marked `New`. It now checks the first example above.
- **AT-178** (What changed is hidden with nothing to compare) keeps its behaviour and should pass unedited, unless it looks the panel up by its heading text.
- **AT-166 to AT-176 and AT-179 to AT-182** (the rest of Reporting) must pass unedited.
- An acceptance test that matches a static file's address exactly (for example `src="/static/js/charts.js"`) may be updated to allow the `?v=` parameter; its behaviour doesn't change.
- No other acceptance test should change.

**Other tests affected:** unit, integration and screen tests of the movers ("What changed"), of how static files are addressed in the templates, and `tests/screens/test_screens.py` may be updated to match the behaviour described here.

## New Features

None.

## Compatibility

No breaking changes beyond those listed above. Page addresses, forms and the CSV export stay the same. Static file addresses gain a `?v=` parameter; the addresses without it keep working. No data migration is needed.

## Stack Changes

None. The existing stack, styling and security rules stay: no inline scripts or styles and no third-party origins.

## Delivery Milestones

None given: the factory chooses.

## Out of Scope

- New charts or reports on the Reporting page.
- Changing how a merchant's name is derived from a description (for example the suburb left on the end of some names).
- Letting the user mark a merchant as regular or one-off by hand.
- Changing the Insights rules, including the subscriptions audit and "Biggest risers".
- Changing the layout of the Breakdown or Top merchants panels: they were only wrong with the previous version's styles.
- Changing how long static files may be cached (`Cache-Control` headers), or naming files by a hash of their contents.
- A build with no version passed in (it reports `0.0.0`, so two such builds share addresses): release images and installs always have a version.
- Exporting, printing or emailing reports.

## Environment

None.
