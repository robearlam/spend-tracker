# PRD — Spend Tracker

## Goal

Spend Tracker is a free, self-hostable web application that anyone can download and run on their own machine to see where their credit card money goes each month and how to reduce that spending. A user uploads their credit card statements as PDFs. The app stores the transactions in a local database, groups each month's spending into common categories, flags unusual payments in each new statement so the user can say what they were, and shows charts and advice on where credit card spending can be cut. It tracks credit card spending only; it does not track income or savings.

It is a generic, public open-source project: nothing in the code, tests, fixtures, documentation, commit history or default configuration may identify or relate to any particular person (see Non-functional Requirements, "No personal data in the repository").

## Users

- **A self-hoster**: anyone who downloads Spend Tracker and runs it for themselves. Each installation has a single user; no multi-user or household sharing. They log in through a web browser, upload a statement roughly once a month (and, at first, a batch of past statements to build history), review flagged payments, correct categories, and browse the dashboard.
- Runs on the user's own hardware with Docker, reached over their home network (assumed: not exposed directly to the public internet; if it is, it sits behind a reverse proxy that provides HTTPS).

## Stack

- **Language / framework:** Python 3.12, FastAPI, server-rendered Jinja2 templates with HTMX.
- **Database:** SQLite (single file, easy to back up) via SQLAlchemy 2 with Alembic migrations.
- **PDF parsing:** pdfplumber.
- **Charts:** Chart.js.
- **Styling:** Tailwind CSS with daisyUI components.
- **Source hosting:** GitHub repository `robearlam/spend-tracker`, private for now and to be made public later.
- **Deployment:** Docker image + `docker-compose.yml`.
- **Ruled out:** any third-party cloud service, telemetry or analytics; transaction data never leaves the server.

## Features

All amounts are shown in the single currency the user chose when creating their account (Feature 1); examples below use AUD (`$`). The currency is a display setting only: the app never converts between currencies and stores amounts exactly as they appear on the statement. Dates are shown in the user's chosen date format (Feature 1); examples below use `DD/MM/YYYY`. Money thresholds below (e.g. the $150 in Feature 5) are in the chosen currency.

### 1. Login

The app requires login. All pages and API routes except the login and first-run pages redirect to `/login` when not logged in.

A single account. There are no default credentials.

**First-run account creation:** on first start, if no account exists, every URL redirects to a one-time "create account" page asking for:
- a username;
- a password (min 12 characters) and confirmation;
- the **currency** they use, chosen from a list of ISO 4217 currencies (assumed: the ~30 most common, e.g. AUD, USD, EUR, GBP, NZD, CAD, JPY, ...), shown as code and name, e.g. `AUD - Australian dollar`. (assumed) Pre-selected: AUD.
- the **date format**: one of `DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD`. It is filled in automatically when a currency is chosen and the user can override it. (assumed) Defaults: `MM/DD/YYYY` for USD; `YYYY-MM-DD` for JPY, CNY and KRW; `DD/MM/YYYY` for all others. Once the user has changed the date format by hand, choosing another currency no longer overwrites it.

Once an account exists, that page returns 404. The currency controls how amounts are displayed throughout the UI: symbol, symbol position, and decimal places (e.g. `$1,234.56` for AUD, `€1,234.56` for EUR (assumed: English number formatting), `¥1,235` for JPY). The date format controls how dates are displayed and how the statement reader resolves ambiguous numeric dates (Feature 2).

**Settings:** the Settings page lets the user change their currency and date format at any time. Changing the currency only changes how amounts are displayed and which currency counts as "foreign" on future imports (Feature 2), never stored amounts. Changing the date format changes display and future imports; already-imported dates are not changed.

Passwords are hashed with argon2id. (assumed) Sessions expire after 30 days of inactivity. Logout is available on every page.

**Change password:** Settings has a "Change password" form asking for the current password, a new password (min 12 characters) and confirmation. On success, all other sessions are logged out; the current one stays logged in.

**Forgotten password:** there is no email, so a forgotten password is reset from the machine running the app, which proves the person owns the installation. The login page has a "Forgot your password?" link to a help page explaining the command. The command:
```
docker compose exec app spend-tracker reset-password
```
prompts for a new password twice (min 12 characters, not echoed), sets it, clears any login lockout, and logs out all sessions. (assumed) `spend-tracker reset-password --username` also prints the username, in case that was forgotten too. No data is lost. The same command works outside Docker (`spend-tracker reset-password` in the app's environment).

**How you'd know it works:**
- Not logged in, visit `/dashboard` → redirected to `/login`.
- Fresh install, visit `/dashboard` → redirected to the create-account page; after creating the account, visiting the create-account URL again → 404.
- Create account with currency `GBP`, import a purchase of `54.20` → shown as `£54.20` everywhere (dashboard, transactions, insights).
- Create account with currency `JPY`, import a purchase of `1500` → shown as `¥1,500`.
- Change currency from `AUD` to `NZD` in Settings → a `$54.20` purchase is still `54.20`, shown as `$54.20` with NZD; no amount changes.
- On the create-account page, choose `USD` → date format field shows `MM/DD/YYYY`; choose `GBP` → `DD/MM/YYYY`; set it by hand to `YYYY-MM-DD`, then choose `EUR` → it stays `YYYY-MM-DD`.
- Account with date format `MM/DD/YYYY`: a transaction on 3 April 2026 is shown as `04/03/2026`; switch to `DD/MM/YYYY` in Settings → shown as `03/04/2026`.
- Passwords `short` or mismatched confirmation → account not created, with `Password must be at least 12 characters` or `Passwords don't match`.
- Log in with the correct username and password → lands on the dashboard.
- Wrong password → stays on login with `Invalid username or password`; no hint which was wrong.
- After 5 failed attempts within 15 minutes, further attempts are refused for 15 minutes (assumed).
- Change password with the wrong current password → `Current password is incorrect`; nothing changes. With the right one → new password works, old one doesn't, another browser that was logged in is logged out.
- Login page → `Forgot your password?` link → help page showing `docker compose exec app spend-tracker reset-password`.
- Run `spend-tracker reset-password`, enter `new-password-123` twice → logging in with it works; all transactions still present; a lockout that was active is cleared.
- Run it with mismatched or too-short passwords → `Passwords don't match` / `Password must be at least 12 characters`; password unchanged.

### 2. PDF credit card statement import

The user uploads one or more credit card statement PDFs (text-based, as downloaded from their bank's internet banking). The app extracts each transaction (date, description, amount) and shows a preview before saving: transactions to import, transactions skipped as duplicates (Feature 3), and lines it couldn't read. The user confirms or cancels. On confirm, transactions are auto-categorised (Feature 4) and checked for anomalies (Feature 5).

**Generic statement reader.** There is no standard credit card statement layout, so the app does not target any particular bank. It reads any text-based statement PDF with a generic, rule-based reader (no AI or external service), which:
- extracts the text lines (and tables, where pdfplumber finds them) from every page;
- treats a line as a transaction when it starts with one or two dates and contains at least one money amount; everything else (headers, summaries, interest notices, page footers) is ignored;
- understands numeric dates with `/`, `-` or `.` separators and 2- or 4-digit years (e.g. `03/04/2026`, `03-04-26`), text-month dates (`03 Apr 2026`, `Apr 03 2026`, `03 Apr`, `Apr 03`; a missing year is taken from the statement period), and `YYYY-MM-DD`. Numeric dates like `03/04/2026` are read in the order of the user's date format (day-first for `DD/MM/YYYY` and `YYYY-MM-DD` users, month-first for `MM/DD/YYYY` users);
- when a line has two dates (e.g. processed date and transaction date), uses the **transaction date**: the earlier of the two;
- ignores any amount marked with a currency other than the user's chosen one: preceded or followed by a different ISO currency code (e.g. `USD 10.00`, `10.00 EUR`) or a symbol that only belongs to another currency (e.g. `€`, `£` for an AUD user). These are foreign-currency details of a purchase; the transaction amount is always the amount charged in the card's currency. Amounts marked with the user's own currency (e.g. `AUD 15.40` for an AUD user) are treated as normal amounts;
- after ignoring foreign-currency amounts, when a line has two amounts, treats the last as a **running balance** and ignores it; the other is the transaction amount;
- recognises credits marked any of these ways: `CR` suffix (`$15.00 CR`), leading minus (`-$15.00` or `-15.00`), trailing minus (`15.00-`), or parentheses (`($15.00)`); anything else is a purchase;
- drops a short number between the date(s) and the description that looks like a card's last 4 digits; the description is the remaining text, as printed;
- classifies a credit whose description contains `PAYMENT` (assumed) as a card repayment, and any other credit as a refund.

**Column check in the preview.** The preview shows how the reader interpreted the statement (which date it used, whether it found a balance column, how credits were marked) and lets the user correct it before importing: swap to the other date column, or mark that there is no balance column. (assumed) The correction is remembered as a "statement layout" (matched by the PDF's column headers) and used automatically next time.

**Statement totals check.** If the statement has a recognisable total for purchases or credits, the preview compares it with the sum of the extracted transactions and shows a warning when they differ (e.g. `Extracted purchases $1,180.20 don't match the statement's $1,195.20: some lines may have been missed`).

Purchases are spending; refunds reduce spending; card repayments are excluded from spending.

**Test fixtures:** all committed test PDFs are **synthetic**, generated by a script in the repository with fictional merchants, card number `0000` and fictional amounts, in several layouts (below). A real statement is never committed.

**Development reference (not part of the product):** a redacted real statement exists locally at `/Users/rob/projects/prds/samples/anz-statement.pdf`. The factory uses it only to check that the generic reader works on a real-world PDF, and to shape Layout A below. It must never be copied into the project folder or the repository at any point (not even temporarily, and never in git history), and must not be named, referenced or quoted in any committed file; the factory reads it from where it is. No code may special-case its bank or layout.

**No bank names:** the README, the import page and all other files never name any bank or card issuer. The README says the app works with most text-based credit card statement PDFs and shows the layouts it understands (Layouts A–C below, with fictional data).

**How you'd know it works:**
- Example (Layout A: two dates, card digits, `CR` credits, running balance): the synthetic fixture statement containing these lines →
  ```
  03/11/2026  01/11/2026  0000  EXAMPLE CARAVAN PARK BRIGHTVALE          $2.00   $1,002.00
  03/11/2026  01/11/2026  0000  SQ *EXAMPLE WINE CELLARS BRIGHTVALE     $55.35   $1,057.35
  03/11/2026  01/11/2026  0000  SQ *EXAMPLE PROVIDORE HILLTON           $13.00   $1,070.35
  03/11/2026  01/11/2026  0000  SQ *EXAMPLE PROVIDORE HILLTON           $38.00   $1,108.35
  04/11/2026  31/10/2026  0000  EXAMPLE SUPERMARKET NORTHTOWN           $84.25   $1,192.60
  05/11/2026  04/11/2026  0000  EXAMPLE ONLINE MARKETPLACE              $15.00 CR $1,177.60
  10/11/2026  10/11/2026  0000  PAYMENT - THANK YOU                  $1,000.00 CR   $177.60
  ```
  → the preview shows 7 transactions: five purchases (2.00, 55.35, 13.00, 38.00, 84.25), a refund of `$15.00` and a repayment of `$1,000.00`, each with the transaction date. The supermarket purchase counts towards October 2026; the rest towards November 2026. Both `EXAMPLE PROVIDORE` rows are imported. November 2026 spend = `$93.35` (2.00 + 55.35 + 13.00 + 38.00 − 15.00).
- Example (Layout B: one date with text month, no balance, minus-sign credits):
  ```
  01 Nov   EXAMPLE CAFE HILLTON             5.50
  02 Nov   EXAMPLE FUEL NORTHTOWN          72.10
  03 Nov   EXAMPLE ONLINE MARKETPLACE     -20.00
  05 Nov   PAYMENT RECEIVED - THANK YOU  -500.00
  ```
  with statement period `01 Nov 2026 to 30 Nov 2026` → 4 transactions dated 01/11/2026, 02/11/2026, 03/11/2026, 05/11/2026: purchases 5.50 and 72.10, refund `$20.00`, repayment `$500.00`.
- Example (Layout C: ISO dates, parentheses credits, no card digits, no balance):
  ```
  2026-11-01  EXAMPLE STREAMING SERVICE      16.99
  2026-11-04  EXAMPLE HARDWARE STORE        (42.00)
  ```
  → a purchase of 16.99 on 01/11/2026 and a refund of `$42.00` on 04/11/2026.
- Example (foreign-currency purchase, AUD user): Layout A line `06/11/2026  04/11/2026  0000  EXAMPLE APP STORE USD 10.00   $15.40   $1,207.25` → one purchase of `$15.40` dated 04/11/2026; the `USD 10.00` is ignored and `$1,207.25` is the balance.
- Example (date order): Layout C-style line `03/04/2026  EXAMPLE CAFE  5.50` for a `MM/DD/YYYY` user → dated **4 March 2026**; for a `DD/MM/YYYY` user → dated **3 April 2026**.
- Example: a Layout A statement where the preview picked the wrong date column → the user switches to the other date column, imports; the next statement with the same headers uses the corrected column without asking.
- Example: a statement whose purchases total is $1,195.20 but whose extracted purchases sum to $1,180.20 → the preview shows the mismatch warning; the user can still import.
- Example: the generic reader reads the local development reference statement and the extracted purchases match its own purchases total (checked locally by the factory, not a committed test; result reported at the checkpoint without quoting any of its contents).
- Example: a PDF with no lines that look like transactions, or an image-only PDF → `Couldn't read any transactions from this PDF`; nothing is saved.
- Example: uploading 12 statements at once → all 12 are previewed together and imported in one confirm.

### 3. Duplicate detection

Importing the same statement twice, or overlapping statements, must not double-count transactions. But genuinely identical purchases (two $5.50 coffees at the same café on the same day) must both be kept.

(assumed) Rule: transactions with the same date, amount and description are counted. If an upload contains N identical transactions and the database already has M of them, the import adds N − M (or none if M ≥ N). Duplicates skipped this way are listed in the preview.

**How you'd know it works:**
- Example: import the synthetic fixture statement, then import it again → second preview shows `0 to import` and every transaction listed as a duplicate.
- Example: a statement with two `01/11/2026 SQ *EXAMPLE CAFE 5.50` rows, imported into an empty database → both are imported. Importing the same statement again → `0 to import`, 2 duplicates.

### 4. Categorisation

Every transaction belongs to exactly one category. Default categories:

- Groceries
- Eating Out & Takeaway
- Bills & Utilities
- Subscriptions
- Transport & Fuel
- Home & Maintenance
- Shopping
- Fun & Entertainment
- Health & Personal Care
- Travel & Holidays
- Gifts & Charity
- Fees & Interest
- Other

**Customising categories.** The list above is created as the default set for every new installation; after that, categories are the user's own, managed on the Categories & Rules page at any time:
- **Add** a category: name (unique, case-insensitive, 1–40 characters) and (assumed) a colour used in charts, picked from a palette; a colour is pre-chosen so it can be skipped.
- **Rename** a category or change its colour: transactions, rules and budgets follow it, and charts and history show the new name.
- **Delete** a category: the app asks where its transactions, learned rules and starter rules should go, pre-selecting Other: `Move 42 transactions and 3 rules from "Fun & Entertainment" to: [Other ▾]`. Its budget is removed.
- **Other** is the fallback for unmatched transactions: it can't be deleted or renamed.
- (assumed) **Reorder** categories by drag-and-drop; the order is used in lists, menus and chart legends.
- (assumed) Starter rules that point at a deleted or renamed category follow the user's choice above; a starter rule never re-creates a deleted category.
- Spending-reduction rule 5 (Feature 7) still finds fees and interest by description keywords if Fees & Interest has been renamed or deleted.

**Merchant name.** Every transaction gets a **merchant name** derived from its description, so the same business is recognised across statements even when the description varies. (assumed) Normalisation: upper-case; strip payment-processor prefixes (`SQ *`, `SP *`, `PAYPAL *`, `ZLR*`, `TST*`, `LS `, `SMP*`, and similar); strip trailing store/terminal numbers, reference numbers, and trailing location (suburb/city, state or country code); collapse spaces. E.g. `SQ *EXAMPLE PROVIDORE HILLTON` → `EXAMPLE PROVIDORE`; `WOOLWORTHS 1234 SYDNEY` → `WOOLWORTHS`; `PAYPAL *EXAMPLESTREAM 4029357733` → `EXAMPLESTREAM`. The merchant name is shown next to the raw description and is also used for "top merchants" (Feature 6) and recurring-payment detection (Features 5 and 7).

**Rules.** Auto-categorisation uses rules matched against the merchant name and description:
- **Starter rules**: shipped with the app, for well-known global brands and services (e.g. Netflix, Spotify, Amazon, Uber, Apple, Google, Airbnb, McDonald's) plus nationally known Australian merchants (e.g. Woolworths, Coles, Aldi, Bunnings, Ampol, Telstra) (no local or personal ones). Matched as "description contains keyword" on whole words (assumed), so `APPLE` matches `APPLE.COM/BILL` but not `PINEAPPLE CAFE`.
- **Learned rules**: created by the user (below), stored in the database, and they persist across restarts and upgrades. A learned rule matches when the transaction's merchant name equals the rule's merchant name (assumed; or, if the user edits it into a keyword, when the description contains it).
- Learned rules always take priority over starter rules; among several matches, the longest keyword wins (assumed).

**Teaching the app a merchant.** Unmatched transactions go to Other and are flagged `couldn't categorise` (Feature 5). When the user sets the category of any transaction (on the review page, the import preview, or the transactions list):
- the app **automatically remembers** it as a learned rule `<merchant name>` → `<category>`, without asking (a "Just this once" checkbox skips creating the rule, e.g. for a one-off gift at a shop normally in Shopping);
- all other transactions with the same merchant name that are still in Other / unreviewed (including the rest of the current import) are re-categorised immediately and their `couldn't categorise` flag cleared;
- (assumed) transactions with that merchant that the user has categorised by hand before are never changed.
- every future import applies the rule automatically: no question asked again.

**Managing rules.** The Categories & Rules page lists all learned rules (merchant name/keyword → category, number of matching transactions, created date) and the starter rules. The user can edit a learned rule's category or keyword, or delete it; they can turn off a starter rule. Editing a rule's category or keyword always asks for confirmation before touching history: "Also re-categorise the N past transactions it matches?" with **Yes** / **No, only future imports**. Nothing in the past changes without a Yes.

**How you'd know it works:**
- Import `WOOLWORTHS 1234 SYDNEY, 54.20` → merchant `WOOLWORTHS`, category Groceries (starter rule).
- Import `SQ *JOES BARBERS HILLTON, 18.00` with no rule → merchant `JOES BARBERS`, category Other, flagged `couldn't categorise`. User sets it to Health & Personal Care → a learned rule `JOES BARBERS → Health & Personal Care` appears on the Categories & Rules page. Next month's statement contains `SQ *JOES BARBERS NORTHTOWN, 18.00` → Health & Personal Care, not flagged, no question asked.
- One import contains three `EXAMPLE BAKERY` transactions, all uncategorised. User categorises one as Eating Out & Takeaway → the other two become Eating Out & Takeaway immediately and leave the review list.
- User sets a `BUNNINGS` purchase (starter rule: Home & Maintenance) to Gifts & Charity with "Just this once" ticked → only that transaction changes; no rule is created; the next Bunnings purchase is Home & Maintenance.
- User sets a `NETFLIX` transaction to Fun & Entertainment (without "Just this once") → learned rule overrides the starter rule; future Netflix transactions → Fun & Entertainment.
- Restart the app (or upgrade to a new version) → learned rules are still there and still applied.
- Fresh install → Categories & Rules lists the 13 default categories.
- Add category `Pets` → it appears in every category picker, can be chosen for transactions and rules, and gets its own colour in charts.
- Add `groceries` when `Groceries` exists → `A category called "Groceries" already exists`.
- Rename `Eating Out & Takeaway` to `Dining` → all its transactions, rules and budget now show `Dining`, including in past months' charts.
- Delete `Gifts & Charity` (5 transactions, 1 learned rule) choosing `Shopping` → the 5 transactions and the rule are now Shopping; `Gifts & Charity` is gone from every list.
- Try to delete or rename `Other` → not allowed; the buttons are disabled with the reason `Other is used for transactions that don't match a rule`.

### 5. Anomalous payment review

After each import, the app flags unusual transactions and asks the user what they were. A transaction is flagged if any of:
- it couldn't be auto-categorised (no rule matched): applies to every transaction, from the first import;
- its amount is more than 3× the median amount in its category over the previous 12 months;
- it is the first transaction ever from that merchant (merchant name, Feature 4) and is over $150;
- it's a recurring payment (same merchant, roughly monthly) whose amount changed by more than 10%.

**History needed:** the last three checks (unusual amount, new merchant, price change) only apply to a transaction when the database holds at least 3 months of transactions before its date (i.e. the earliest transaction is at least 3 calendar months earlier). This stops a first bulk import of past statements flooding the review list: those older transactions are only checked for "couldn't categorise". Checks are run on import and are not re-run on older transactions when more history is imported later.

A transaction can have more than one reason; all are shown. The review page lists flagged transactions with their reasons. For each, the user can set the category, add a note (e.g. "new hot water system part"), and mark it reviewed. The unreviewed count is shown on the dashboard and in the navigation.

**How you'd know it works:**
- History: Groceries transactions with median $50 over 12 months. Import `WOOLWORTHS, 210.00` → flagged `3× your usual Groceries spend`.
- Netflix $16.99 for 6 months, new statement has Netflix $18.99 → flagged `recurring payment increased 12%`.
- `ACME WIDGETS PTY, 45.00` with no matching rule → flagged `couldn't categorise`.
- User adds note `big family shop` and marks reviewed → it leaves the review list; note shows on the transaction.
- Empty database; import 12 statements covering Jan–Dec 2025 in one go, including a $400 purchase at a new merchant in February 2025 → it is **not** flagged as `new merchant` (no 3 months of earlier history); only uncategorised transactions are flagged.
- Same database; import the January 2026 statement with a $400 purchase at a new merchant → flagged `new merchant over $150`.

### 6. Monthly dashboard and charts

Spending is grouped **by calendar month of the transaction date**, regardless of which statement a transaction came from (a statement spanning 16/12/2023 to 15/01/2024 contributes to both December 2023 and January 2024). Throughout the app, "this month" means the selected calendar month, "previous month" the calendar month before it, and "12-month average" the average of the 12 calendar months before it (or as many as have data).

For a selected month (default: the latest month with data):
- total spend, and change vs the previous month and vs the 12-month average;
- spend by category (doughnut chart and table);
- spend over time: stacked bar chart of category totals for the last 12 months;
- top 10 merchants by spend in the month;
- transaction list, filterable by category and searchable by description.

Spend = purchases minus refunds; card repayments are excluded.

**How you'd know it works:**
- Example: with only these transactions imported:
  ```
  03/01/2024  WOOLWORTHS 1234 SYDNEY   54.20
  05/01/2024  NETFLIX.COM              16.99
  07/01/2024  AMAZON AU REFUND        -15.00   (Shopping)
  10/01/2024  PAYMENT - THANK YOU    -500.00   (repayment)
  28/12/2023  COLES 0456 SYDNEY        80.00
  ```
  January 2024 selected → total `$56.19` (the 28/12/2023 Coles purchase counts in December 2023, not January); Groceries `$54.20`, Subscriptions `$16.99`, Shopping `-$15.00`; the repayment is not counted; top merchants list WOOLWORTHS first.

### 7. Spending reduction insights

An Insights page of plain-language recommendations for reducing credit card spending, computed for the selected month from the user's own data. Recommendations are produced by fixed, explainable rules (no AI, nothing sent off the server). Each recommendation shows: what was found, the transactions behind it (click through), and an **estimated annual saving**. The page lists them **ranked by estimated annual saving**, largest first, with the total potential saving at the top.

Recommendation rules (thresholds are constants in one place in the code, so they can be tuned later):

1. **Category creep**: a category this month is more than 20% (and at least $20) above its 12-month average. Saving = the excess × 12.
2. **Subscriptions audit**: every recurring payment (same merchant, charged in at least 3 of the last 4 months at a similar amount, ±10%) with its monthly and annual cost, and the total. Extra notes on: subscriptions started in the last 3 months (`New this quarter`); two or more recurring payments in the same category (e.g. 3 streaming services: `You have 3 recurring payments in Subscriptions costing $515.76/year`). Saving = the annual cost of the subscription(s) highlighted.
3. **Price rises**: recurring payments whose amount went up in the last 12 months. Saving = increase × 12.
4. **Frequent small purchases**: a merchant with 8 or more purchases under $25 each in the month (e.g. coffee, convenience stores). Saving shown for halving them: (month's total for that merchant ÷ 2) × 12.
5. **Fees and interest**: any transaction in Fees & Interest, or whose description contains `INTEREST`, `LATE FEE`, `OVERLIMIT`, `FOREIGN TRANSACTION FEE`, `INTL TRANSACTION FEE`, `CASH ADVANCE`. Saving = their 12-month total, with a tip (e.g. paying the closing balance in full avoids interest; a no-foreign-fee card avoids FX fees).
6. **Biggest risers**: the 3 merchants whose spend grew most vs their 12-month monthly average (minimum $30 increase).
7. **Budgets**: optional monthly budget per category, set on the Insights or Categories page. Over-budget categories are highlighted here and on the dashboard. (assumed) A "Suggest budgets" button proposes each category's budget as 10% below its 3-month average, rounded to the nearest $10; the user can accept or edit them.

The user can dismiss a recommendation ("Not relevant"); a dismissed subscription or merchant isn't recommended again unless its amount changes.

The Dashboard shows the top 3 recommendations and a link to the Insights page.

Recommendations need history: with less than 3 months of data, the page says `Import at least 3 months of statements for recommendations` and only shows rules 2 (once possible), 5 and 7.

**How you'd know it works:**
- Example: Eating Out averages $200/month over 12 months; this month is $290 → `Eating Out & Takeaway is $90 (45%) above your 12-month average`, estimated saving `$1,080/year`.
- Example: Netflix $16.99 and Spotify $13.99 charged monthly for 4 months → subscriptions list shows both, total `$30.98/month`, `$371.76/year`.
- Example: Netflix $16.99, Disney+ $13.99 and Stan $12.00, all recurring and all in Subscriptions → `You have 3 recurring payments in Subscriptions costing $515.76/year`.
- Example: Netflix $16.99 for 6 months then $18.99 → `Netflix went up $2.00/month`, estimated saving `$24/year`.
- Example: 20 purchases at `EXAMPLE CAFE` this month, $5.50 each ($110) → `20 purchases at EXAMPLE CAFE this month ($110). Halving that would save about $660/year`.
- Example: `INTEREST CHARGED 42.18` this month → fees recommendation listing it, with the pay-in-full tip.
- Example: Groceries budget $600, this month $680 → Groceries shown as `$80 over budget`.
- Example: Groceries 3-month average $700 → "Suggest budgets" proposes `$630`.
- Example: with recommendations worth $1,080, $660 and $24 a year → listed in that order, total `$1,764/year` at the top.
- Example: dismiss the Spotify subscription recommendation → it's gone next month; if Spotify's price changes, it comes back.

### 8. Editing transactions and managing imports

**Editing a transaction.** From the transactions list, review page or import preview, the user can edit a transaction's **date**, **amount**, **merchant name**, category and note. The description stays as printed on the statement (read-only) so it can always be traced back.
- Edited transactions show an `Edited` marker; hovering or opening it shows the original imported values. (assumed) A "Revert to original" button restores them.
- All reports, charts, insights and anomaly checks use the edited values (e.g. moving a date into another month moves it in the monthly totals).
- Duplicate detection (Feature 3) always compares against the **original** imported date, amount and description, so re-importing the same statement after editing doesn't create duplicates.
- Amount: a positive number; the transaction type (purchase, refund, repayment) can also be changed (assumed).
- **Merchant name:** renaming a merchant (e.g. `EXAMPLE PROVIDORE` → `Hilltop Deli`) asks: `Rename all 14 transactions from EXAMPLE PROVIDORE, and future ones, to "Hilltop Deli"?` with **Yes** / **Just this transaction**. With Yes, the app stores a merchant alias, so future imports whose merchant name is `EXAMPLE PROVIDORE` get `Hilltop Deli`, and any learned rule for that merchant follows the new name. With "Just this transaction", only that one changes. Merchant aliases are listed and can be deleted on the Categories & Rules page.

**Deleting a transaction.** Any transaction can be deleted (with a confirmation). It disappears from all reports. (assumed) Re-importing the statement it came from brings it back.

**Import history.** An Import history page (under Import) lists every import: date and time, file name(s), statement period if found, number of transactions imported, and number skipped as duplicates. Each import has **Delete this import**, which, after confirmation (`Delete this import and its 52 transactions? This can't be undone.`), deletes every transaction from that import, including edits and notes on them, and clears their review flags. Learned rules, merchant aliases, categories and budgets are kept. The statement can then be imported again.

**How you'd know it works:**
- Example: edit a `$55.35` purchase on 01/11/2026 to `$45.35` on 30/10/2026 → November 2026 spend drops by $55.35, October 2026 rises by $45.35; the transaction shows `Edited` with original `01/11/2026, $55.35`.
- Example: after that edit, re-import the same statement → `0 to import`; the edited transaction is listed as a duplicate and keeps its edits.
- Example: rename merchant `EXAMPLE PROVIDORE` to `Hilltop Deli` choosing Yes → all its past transactions show `Hilltop Deli`, top merchants shows `Hilltop Deli`, and next month's `SQ *EXAMPLE PROVIDORE HILLTON` imports as `Hilltop Deli`.
- Example: delete one transaction → gone from transactions list and monthly totals.
- Example: import history shows the November 2026 statement with `7 imported, 0 duplicates`; Delete this import → those 7 transactions are gone, the dashboard no longer shows them, and the learned rule `JOES BARBERS → Health & Personal Care` still exists; importing the same PDF again → `7 to import`.

### 9. Docker deployment

`docker compose up -d` starts the app on port 8000 (assumed; configurable with `SPEND_TRACKER_PORT`) with the SQLite database on a named volume, so data survives container rebuilds. The `docker-compose.yml` can either build the image locally or use a published image (Feature 10). The README explains how to run it, back it up and upgrade it, for any user.

**How you'd know it works:**
- On a fresh Docker host, `docker compose up -d` → app reachable on `http://localhost:8000` and shows the create-account page.
- `docker compose down && docker compose up -d` → data intact.
- `docker compose exec app id -u` → not `0` (the app does not run as root).

### 10. Versioning and GitHub releases

Spend Tracker is versioned with Semantic Versioning (`MAJOR.MINOR.PATCH`) and every release is a GitHub Release on `robearlam/spend-tracker`, so users always know which version is running and can upgrade to a newer one.

- The version lives in one place: the newest release tag (`vX.Y.Z`). The app reads it from its installed package, which is built with that version. Before the first release it counts as `0.1.0`. (Changed 2026-12-22: it was a line in `pyproject.toml`, which meant a release had to commit to `main`, and the protected `main` refused that commit.)
- Releases are created manually and only manually: the maintainer iterates on features without releasing, then runs a **manually triggered GitHub Actions workflow** (`workflow_dispatch`, "Release") from the GitHub Actions page, choosing a bump of `major`, `minor` or `patch`. The workflow runs the tests (and stops if they fail); computes the new version from the newest release tag; builds the Docker image for `linux/amd64` with that version and pushes it to GitHub Container Registry as `ghcr.io/robearlam/spend-tracker:X.Y.Z` and `:latest`; tags the commit `vX.Y.Z`; and creates a GitHub Release `vX.Y.Z` with release notes generated from the commits since the previous tag, plus the source tarball.
- (assumed) `CHANGELOG.md` is kept, and a `RELEASING.md` explains when to bump MAJOR (breaking change, e.g. a data migration that can't be undone or changed configuration), MINOR (new feature) or PATCH (fix).
- The running version is shown in the app's footer and on the Settings page.
- `docker-compose.yml` can use `ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}`. Upgrade = `docker compose pull && docker compose up -d`. Database migrations run automatically on start-up; data is kept.

**How you'd know it works:**
- Example: the newest release tag is `v1.2.0`; run the Release workflow with `minor` → tag `v1.3.0` exists on the released commit, `main` has no new commit, a GitHub Release `v1.3.0` exists with release notes, and `ghcr.io/robearlam/spend-tracker:1.3.0` can be pulled.
- Example: from `1.3.0`, `patch` → `1.3.1`; `major` → `2.0.0`.
- Example: run the Release workflow while a test fails → workflow fails; no tag, release or image.
- Example: pushing commits to `main` without running the workflow → no release and no new version.
- Example: app running 1.2.0 → footer shows `Spend Tracker v1.2.0`.
- Example: Docker install on 1.2.0 with data; 1.3.0 published; `docker compose pull && docker compose up -d` → footer shows `v1.3.0`, all transactions still present.

## User Interface

Design: factory/design/

Left sidebar navigation: Dashboard, Transactions, Import, Review (with unreviewed count badge), Insights, Categories & Rules, Settings. Light and dark mode following the system setting. Desktop first, usable on a phone. Amounts formatted in the user's chosen currency (e.g. `$1,234.56` for AUD); dates in the user's chosen date format. The create-account page and Settings both have the currency and date format fields. Follow the design from the Design tab.

## Non-functional Requirements

**Security** (the app holds personal financial data and will be published for anyone to run):
- No default credentials; first-run account creation only (Feature 1). Passwords hashed with argon2id.
- Session cookies `HttpOnly`, `SameSite=Lax`, and `Secure` when served over HTTPS (setting `SPEND_TRACKER_SECURE_COOKIES=true`); sessions are invalidated on logout.
- CSRF protection on every state-changing request.
- Login rate limiting: 5 failed attempts per 15 minutes locks login for 15 minutes.
- Security headers on every response: a Content-Security-Policy with no inline scripts and no third-party origins (all JS, CSS and fonts served locally, no CDNs), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`.
- Uploads: only PDFs are accepted (checked by content, not just extension), max 10 MB per file and 24 files per upload (assumed); files are parsed in memory or a temp location and never kept after import.
- All database access through the ORM or parameterised queries; all output escaped by the template engine.
- The session secret is generated on first start and stored in the data volume if `SPEND_TRACKER_SECRET_KEY` isn't set; it is never committed or logged. Logs never contain transaction descriptions, amounts or passwords.
- The container runs as a non-root user.
- CI runs dependency vulnerability scanning (`pip-audit`) and a static security check (`bandit`) on every push; the build fails on high-severity findings.
- `SECURITY.md` explains how to report a vulnerability (via GitHub private vulnerability reporting).

**No personal data in the repository:** no real names, email addresses, bank or card-issuer names tied to the maintainer, card numbers, real transactions, real merchant histories, local file paths or hostnames may appear in code, tests, fixtures, docs, seed data, screenshots or commit messages. The only maintainer-identifying string allowed is the repository/image path `robearlam/spend-tracker`. All examples and fixtures use fictional data.

**Other:**
- (assumed) Dashboard loads in under 1 second with 10 years of data (~20,000 transactions).
- (assumed) Importing 12 statements at once completes in under 30 seconds.
- Backup: Settings page has "Export all transactions as CSV".
- License: (assumed) MIT, in `LICENSE`.

## Delivery Milestones

1. **Import and see it**: Features 1, 2, 3, 4, 6, 8 and 9. Log in, import statements, fix or undo imports, see categorised monthly charts in Docker locally.
2. **Anomalies and insights**: Features 5 and 7.
3. **Release it**: Feature 10 (versioning, GitHub Releases, published Docker image).

## Out of Scope

- Proxmox LXC installer: planned as a later follow-up PRD, once the repository is public.
- Making the repository public, and the pre-publication tidy-up (git author details, the factory's working files): done by the maintainer later.
- CSV import of historical transactions: planned as a later follow-up PRD.
- Checking GitHub for newer versions from inside the app: planned for later.
- AI-generated summaries or recommendations (including local models such as Ollama): possibly a later follow-up; recommendations in this build are rule-based only.
- ARM Docker images: x86-64 (`linux/amd64`) only for now.
- Guaranteed support for every bank's statement: the generic reader aims to handle common layouts; unusual ones may need corrections in the preview or a future improvement.
- Income, savings and bank (non-credit-card) accounts: credit card spending only.
- Multiple users or shared household accounts.
- A "reset categories to defaults" option.
- Currency conversion of any kind, exchange rates, or more than one currency per installation: the chosen currency is a display setting only. Foreign-currency purchases are imported at the amount the statement charged in the card's currency.
- (assumed) Connecting directly to banks (Open Banking / CDR) or automatic statement downloads.
- (assumed) OCR of scanned PDFs.
- (assumed) Mobile apps.

## Environment

No external services or secrets are needed to run or test the app. `SPEND_TRACKER_SECRET_KEY` is optional (generated on first start if not set).

CI is GitHub Actions on the private repository `robearlam/spend-tracker`. The release workflow uses the built-in `GITHUB_TOKEN` (with `contents: write` and `packages: write`) to create releases and push to GitHub Container Registry, so no extra secrets are needed. While the repository is private, the published image is private too, so pulling it needs `docker login ghcr.io`; locally the user can build the image instead. (assumed) The maintainer creates the repository and runs the Release workflow; the factory writes the workflows but never publishes a release. If `main` has branch protection, the release workflow's bump commit needs it to allow GitHub Actions to push.
