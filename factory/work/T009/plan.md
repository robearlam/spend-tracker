# Task Plan — T009: Categorisation, learned rules and the Categories & Rules page

Task: T009
Run: RUN-2026-12-20-T009-PLAN
Date: 2026-12-20

## Goal

Every imported transaction is categorised on confirm from the user's learned rules first, then the
shipped starter rules, and falls back to Other. When the user sets a transaction's category in a new
edit drawer, the app remembers the merchant as a learned rule (unless "Just this once"), moves the
merchant's other not-hand-categorised transactions, and applies the rule to every future import. The
Categories & Rules page (`/categories`) lists the categories (with transaction counts) and the
learned and starter rules (with search and a Starter / Yours filter).

## Acceptance Criteria

Refined from the task (scope is unchanged):

1. **AT-032 to AT-038 are enabled** in `tests/acceptance/test_f04_categorisation.py` by deleting the
   `@pytest.mark.skip(...)` decorator only (the first six tests and
   `test_f04_fresh_install_lists_the_thirteen_default_categories`); assertions are untouched. The
   other four tests in that file (add, unique, rename, delete, Other controls) stay pending for T011.
   - AT-032 `WOOLWORTHS 1234 SYDNEY` imports as merchant `WOOLWORTHS`, Groceries.
   - AT-033 `SQ *JOES BARBERS HILLTON` is Other; set to Health & Personal Care gives one "Yours" rule
     `JOES BARBERS`; next month's `... NORTHTOWN` is Health & Personal Care with no question asked.
   - AT-034 three `EXAMPLE BAKERY` rows: categorising one moves the other two.
   - AT-035 BUNNINGS set to Gifts & Charity with "Just this once": only that row changes, no rule,
     the next Bunnings purchase is Home & Maintenance.
   - AT-036 NETFLIX set to Fun & Entertainment: the learned rule beats the starter rule next import.
   - AT-037 learned rules are listed and applied after `Site.restart()`.
   - AT-038 a fresh install's Categories & Rules page lists the 13 default categories in order.
2. **Categoriser rules** (pure, `domain/categorisation.py`):
   - A learned rule beats any starter rule, whatever the keyword lengths.
   - Within a tier the longest keyword wins; ties go to a merchant-kind learned rule, then the lowest
     id (learned) or file order (starter), so the result is deterministic.
   - Starter keywords match whole words only: `APPLE` matches `APPLE.COM/BILL`, not `PINEAPPLE CAFE`.
   - A learned `merchant` rule matches when the transaction's merchant equals the value; a learned
     `keyword` rule matches when the description contains it. Both ignore case and repeated spaces.
   - Disabled starter rules are skipped.
   - `categorised_by` is `starter`, `learned`, `user` or `none`; no match gives Other and `none`.
   - Repayments are never categorised (Other, `none`): they are not spending.
3. **Import**: `confirm_import` sets `category_id` and `categorised_by` per row from the categoriser.
   The preview shows each row's predicted category (today it shows Other for all). Learned rules
   learned after the preview was made are used at confirm.
4. **Edit drawer** (`/transactions/{id}/edit`, matches `transaction-edit.png`): header "Edit
   transaction" with close; a summary card (description in mono, `date · Type`, amount); a Category
   picker with colour dot; "Was: <old>" when changed; the rule offer; a Note textarea; sticky footer
   Cancel / Save. It opens from the pencil button (desktop) or the row (phone, full-screen sheet), via
   HTMX, and also works as a plain page without JavaScript. Esc and the close button close it and
   focus returns to the row's edit link.
   - The rule offer appears only after the category is changed: accent-soft panel, checked checkbox
     "Always categorise descriptions containing this keyword as **Category**", the merchant name
     pre-filled in an editable mono input, hint "Applies to future imports. Shorten the keyword to
     match more descriptions." and the words "Untick for Just this once".
   - Saving with a changed category: sets the category and `categorised_by = user`; unless the box is
     unticked, creates (or updates) the learned rule and re-categorises every other transaction that
     matches it and is not hand-categorised and is still in Other or unreviewed (including the rest
     of the current import). With the box unticked only that transaction changes.
   - Saving an unchanged category creates no rule. The note is saved either way.
   - Repayments have no edit button; their edit URL returns 404.
5. **Categories & Rules page** (`/categories`, matches the list parts of `categories.png`): Categories
   card (colour dot, name, transactions count; Other shown last like the others) and Rules card
   (search box, source filter, table "Merchant or keyword" / Category / Source / Matches, paged by
   10, learned rules first newest first with the newest highlighted and its created date shown,
   starters after, alphabetical). Budget, add, edit, delete, rename and reorder controls are not
   built (T011, M2).
6. **Persistence**: `learned_rule` and `starter_rule_setting` tables exist through one new Alembic
   revision; learned rules survive `Site.restart` and are applied to the next import.
7. **Starter rules file** `domain/data/starter_rules.toml` loads, has unique stable keys, upper-case
   keywords, valid default category keys, no entry matching a `.hygiene-denylist` term, and only
   global brands and nationally known Australian merchants.
8. **Security**: `/categories`, `GET /transactions/{id}/edit` and `POST /transactions/{id}/edit`
   redirect a logged-out visitor to `/login` (303); the POST without a CSRF token is 403.
9. **Screens**: `transaction-edit` and `categories` move from `PENDING` to `DELIVERED` in
   `tests/screens/test_screens.py`; both render at 1440 px (the drawer is also checked at 390 px).
10. `factory/validate all` passes.

PRD acceptance tests turned on: AT-032, AT-033, AT-034, AT-035, AT-036, AT-037, AT-038.

## Design

### UI

**Categories & Rules page** (`web/templates/categories/index.html`, extends `frame.html`, content max
1200 px, `active="categories"`): header "Categories & Rules" with the mockup's subtitle "Categories
group your spending. Rules decide which category a new transaction goes into." Two cards side by
side from 1024 px, stacked below.
- Categories card: title "Categories"; rows `data-testid="category-row"` with
  `<span class="cat-dot cat-N">`, name `data-testid="category-name"`, muted transaction count
  `data-testid="category-count"`. A `data-colour="cat-N"` attribute on the row (read later by T011).
- Rules card: title "Rules"; a GET form (`role="search"`) with search input `q` (placeholder "Search
  keywords", `aria-label`) and a source `<select name="source" data-autosubmit>` (All sources,
  Yours, Starter) plus a visually hidden Search button, as the Transactions page does. Table headers
  uppercase 12 px: Merchant or keyword, Category, Source, Matches. Row `data-testid="rule-row"`
  with `rule-keyword` (mono pill; learned rules add a small muted "merchant" or "keyword" note),
  `rule-category` (category tag with dot), `rule-source` (badge "Yours" accent-soft, "Starter"
  grey; a muted `<time datetime>` of the created date under Yours), `rule-matches` (right aligned,
  tabular). The newest learned rule's row has the accent-soft background. A turned-off starter rule
  is muted with an "Off" tag (nothing turns one off until T011). Footer "Showing 1-10 of 74 rules ·
  your rules are checked before starter rules" and the numbered pager with `rel="next"/"prev"`.
  Empty state for no match: "No rules match" with Clear filters. On phones the table rows become
  stacked cards like the Transactions page.
- Page order of tab stops follows the visual order; focus ring from tokens; no inline styles.

**Edit drawer** (`transactions/_edit_drawer.html`, swapped into `<div id="drawer">` that
`transactions/index.html` gains; full page `transactions/edit.html` renders the same form partial
inside a card for non-HTMX requests):
- Wrapper: `role="dialog" aria-modal="true" aria-labelledby`, fixed right, 480 px
  (`w-full max-w-[480px]`, full screen under 768 px), scrim behind (click closes), 200 ms slide that
  `motion-reduce` removes. Header: "Edit transaction" and a close button (`aria-label="Close"`, 44 px
  on phones). Body scrolls; footer sticky: Cancel (secondary, a link to `next` so it works without
  JS) and Save (primary).
- Summary card (surface-muted): description in mono, `<date> · Purchase|Refund`, amount right (money
  filter; refunds green with minus as in the list).
- Category field: label "Category", dot + select (`name="category_id"`, options with
  `data-colour="N"`, current selected, `data-original-name`). `app.js` updates the dot class and
  shows `[data-category-was]` ("Was: Other") and the rule offer when the value differs from the
  original, and hides them when it is restored. Without JavaScript the offer is always visible.
- Rule offer (`[data-rule-offer]`): described in criterion 4. Fields: checkbox
  `name="remember_rule"` checked, text input `name="rule_keyword"` value = the merchant name,
  mono, label tied to it. The category name in the sentence is bold and kept in step by `app.js`.
- Note: label "Note (optional)", textarea `name="note"`, placeholder "e.g. new hot water system part".
- Hidden: `csrf_token`, `next` (the list URL to return to).
- Error state: an unknown category re-renders the drawer with `Choose a category` under the select
  (400).
- Macro additions in `templates/macros/`: `category_select.html` (dot + select; reused by T011/T012),
  `drawer.html` (the shell, reused by T012 and review). Category tags reuse `category_tag`.
- JS (`static/js/app.js`, no inline script, no `hx-on`): drawer open focus, Esc / close / scrim /
  Cancel handling that empties `#drawer` and refocuses the opener (recorded from the `htmx:beforeRequest`
  source element), category change toggling as above.
- Transactions list changes: the disabled pencil becomes `<a href="/transactions/{id}/edit?next=...">`
  with `hx-get`, `hx-target="#drawer"`, `aria-label="Edit transaction"` for non-repayments; on
  phones the link is stretched over the card (`after:absolute after:inset-0`) so tapping the row opens
  it and the touch target is at least 44 px.

### API contract (HTTP routes and forms)

| Route | Behaviour |
|---|---|
| `GET /categories?q=&source=all\|yours\|starter&page=` | Full page. Unknown `source` means all; page clamped. |
| `GET /transactions/{id}/edit?next=` | `HX-Request`: the drawer fragment. Otherwise the full page. 404 for a missing id or a repayment. |
| `POST /transactions/{id}/edit` form: `csrf_token`, `next`, `category_id`, `note` (optional: absent keeps the note, empty clears it), `remember_rule` (checkbox, absent means just this once), `rule_keyword` | Success: non-HTMX 303 to `next`; HTMX 200 with `HX-Redirect: next` (the list changes in many rows, so it reloads). Unknown category: 400 with the drawer/page and `Choose a category`. 404 as above. |

`next` is accepted only when it starts with `/transactions` and not `//` (else `/transactions`), so it
cannot redirect off site. Both routes sit behind the existing app-wide login dependency and CSRF
middleware, with nothing exempted.

### Data model (Alembic revision `0006`, hand-reviewed, one revision)

- `learned_rule`: `id` int PK; `kind` String(16) (`merchant` | `keyword`); `value` String(255)
  (upper-case, single-spaced); `category_id` FK `category.id` ON DELETE RESTRICT (T011 moves rules
  before it deletes a category); `created_at` UtcDateTime; unique `(kind, value)`.
- `starter_rule_setting`: `rule_key` String(64) PK (the stable key in the TOML); `enabled` Boolean
  (default true); `category_id` nullable FK `category.id` ON DELETE SET NULL (the override after a
  rename or delete, written by T011). No row means enabled with the default category.
- `models.py` gets `LearnedRule` and `StarterRuleSetting`; `transaction.categorised_by` already exists.
- Starter rules are data, not rows: `domain/data/starter_rules.toml`, `[[rule]]` tables with `key`,
  `keyword` (upper case) and `category` (a key from `DEFAULT_CATEGORIES`). About 70 entries. Examples
  of intent: NETFLIX, SPOTIFY, STAN, DISNEY+ to Subscriptions; WOOLWORTHS, COLES, ALDI to Groceries;
  BUNNINGS to Home & Maintenance; AMPOL, BP, SHELL to Transport & Fuel; UBER to Transport & Fuel and
  UBER EATS to Eating Out (longest keyword wins); MCDONALD'S, MCDONALDS, KFC, DOMINO'S to Eating Out;
  AIRBNB, QANTAS, JETSTAR to Travel & Holidays; TELSTRA, OPTUS to Bills & Utilities; AMAZON, KMART,
  OFFICEWORKS to Shopping; APPLE.COM/BILL style via keyword `APPLE` and `GOOGLE` to Subscriptions.
  No bank, card issuer, local or personal names, and none of the design mockups' invented merchants.

## Approach

Keep one pure matching function, one service that builds its inputs from the database, and thin
routes.

**Domain.**
- `domain/categorisation.py`: `RuleKind` and `CategorisedBy` (`StrEnum`), `normalise_text`
  (upper, collapse spaces), frozen slotted dataclasses `LearnedRuleSpec(id, kind, value,
  category_id)`, `StarterRuleSpec(key, keyword, category_id, enabled)` and `RuleMatch(category_id,
  categorised_by, rule_ref)`, and `categorise(description, merchant, learned, starter) -> RuleMatch |
  None`. Whole-word check is `(?<![A-Z0-9])` + `re.escape(keyword)` + `(?![A-Z0-9])` on the
  normalised description. Also `matches_learned(spec, description, merchant)` and
  `matches_starter(...)`, used for the rule match counts.
- `domain/starter_rules.py`: `StarterRule(key, keyword, category_key)` and `load_starter_rules()`
  (`functools.cache`, `tomllib` over `importlib.resources.files("spend_tracker.domain") /
  "data" / "starter_rules.toml"`). It validates unique keys, upper-case keywords and known category
  keys and raises `ValueError` at load, so a bad file fails the unit test, not production. The
  TOML ships automatically with the uv_build package; a unit test reads it through the loader so
  packaging is exercised by the Docker build later.
- `domain/thresholds.py`: `RULES_PAGE_SIZE = 10  # (assumed) PRD F4: rules list rows per page`.
- `domain/errors.py`: `TransactionNotFoundError` and `UnknownCategoryError` (message
  `Choose a category`).

**Database.**
- Models and revision `0006` as above.
- `db/repositories/rules.py`: learned rule CRUD used here (`find`, `insert`), learned and starter
  setting loads, and `match_inputs(session)` returning `(merchant, original_description, count)`
  grouped in SQL, so rule match counts are computed in Python over distinct descriptions, never over
  every row.
- `db/repositories/transactions.py`: `recategorise(session, ...)` is one `UPDATE ... WHERE` that
  excludes the edited id, repayments and `categorised_by = 'user'`, requires `reviewed = false OR
  category_id = other`, and selects by merchant equality or (keyword rules) `original_description`
  ILIKE with the existing escaped `_like_pattern`; returns the row count. Also `category_counts`
  (grouped count per category) for the Categories card.

**Services.**
- `services/rules.py`:
  - `Assignment(category_id, name, colour_index, categorised_by)` and `Categoriser` built by
    `load_categoriser(session)`: loads learned rules, starter settings and categories once; resolves
    each starter rule's category as setting override, else the default category's row by `name_key`
    (a starter rule whose category cannot be resolved is inactive: it never re-creates a deleted
    category); `assign(description, merchant, kind)` returns the `Assignment` (repayment or no match
    gives Other / `none`).
  - `learn_rule(session, clock, *, merchant, keyword, category_id)`: decides `merchant` vs `keyword`
    (normalised keyword equals normalised merchant, or is blank, means merchant), upserts on
    `(kind, value)` (re-teaching changes the category and keeps `created_at`), no commit.
  - `recategorise_matching(session, *, kind, value, category_id, exclude_id)`: the shared step T011
    and T012 reuse; no commit; returns the count.
  - `list_rules(session, *, search, source, page) -> RuleList`: builds learned and starter rows,
    match counts, newest flag, filters (search on keyword text, source), orders, pages.
- `services/categories.py`: `list_categories(session) -> list[CategoryRow]` (id, name,
  colour_index, transaction_count, is_other) in `sort_order`; `category_choices(session)` for
  pickers.
- `services/transactions.py`: `EditView`, `get_edit_view(session, id)`, and `save_edit(session,
  clock, id, *, category_id, note, remember_rule, rule_keyword) -> SaveResult(category_changed,
  rule_created, recategorised)`; a single `session.commit()`. T012 extends `save_edit`.
- `services/paging.py`: `Pagination` and the numbered-window helper move out of
  `services/transactions.py` (behaviour unchanged, its tests keep passing) so the rules list reuses
  them.
- `services/imports.py`: `PreviewRow` gains `category: CategoryTag | None` and
  `categorised_by`; `_classify` finishes by assigning each fresh row through one `Categoriser` (the
  pending payload does not store categories, so the preview always reflects current rules);
  `confirm_import` inserts `category_id` and `categorised_by` from that assignment;
  `import_category` and the route's `category` context are removed in favour of `row.category`.

**Web.**
- `web/routes/categories.py` (new router, registered in `app.py`) and the two edit routes in
  `web/routes/transactions.py`; templates and macros as designed; `nav.html` already links
  `/categories`.
- Routes parse input, call one service, render. No rules in templates. Logs carry counts and ids only
  (`Rule learned: id %d, %d transactions moved`), never merchants or descriptions.

**Test driver (`tests/support/site.py`).** Implement, keeping each docstring's contract:
- `categories()`: GET `/categories`, return `category-name` texts in order.
- `category_options()`: open the edit drawer of the newest transaction and return the select's
  labels. (It needs one transaction; see Risks for T011.)
- `rules()`: GET `/categories?source=all`, follow `rel="next"` pages, one `RuleRow` per `rule-row`
  (`source` is "Starter" or "Yours", `keyword`, `category`, `matches`).
- `edit_transaction(...)`: GET the edit page, read the select's label to value map and the prefilled
  `rule_keyword`, POST with the CSRF token, `next`, the chosen category, `note` only if given, and
  `remember_rule=on` unless `just_this_once`; follow the redirect and return the page text. The
  T012 arguments (`date_`, `amount`, `kind`, `merchant`, `rename_all`) raise `NotImplementedError`
  naming T012 until that task adds them. Add a `textarea_value` helper to `tests/support/html.py`
  for reading the existing note.

## Slices

1. **Domain core.** `domain/categorisation.py`, `domain/starter_rules.py`, the TOML file,
   `RULES_PAGE_SIZE`, the two errors; unit tests (`test_categorisation.py`, `test_starter_rules.py`).
2. **Schema.** Models, revision `0006`, migration tests added to `tests/integration/test_migrations.py`.
3. **Rules service and import.** `db/repositories/rules.py`, `services/rules.py` (categoriser, learn,
   recategorise), `services/imports.py` changes, repository `recategorise` and `category_counts`;
   unit tests with `db_session`. Fix existing tests that assumed "everything is Other" if a
   starter rule now applies (the current `EXAMPLE ...` fixtures should not match).
4. **Edit service.** `get_edit_view`, `save_edit`, `services/paging.py` extraction; unit tests.
5. **Edit drawer UI.** Routes, `_edit_drawer.html`, `edit.html`, macros `drawer` and
   `category_select`, transaction list edit links, `app.js`; integration route tests.
6. **Categories & Rules page.** `services/categories.py`, `list_rules`, route, template; preview rows
   show predicted categories; integration route tests.
7. **Driver and acceptance.** `Site.categories`, `category_options`, `rules`, `edit_transaction`;
   delete the seven skip decorators (AT-032 to AT-038); run the acceptance module.
8. **Screens, browser tests and validation.** Add `transaction-edit` and `categories` to `DELIVERED`
   with their drivers; browser tests; `factory/validate build`, `lint`, `typecheck`, `test`,
   `screens`, then `all`; compare the PNGs with the mockups at desktop and phone width.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 (AT-032 to AT-038) | `tests/acceptance/test_f04_categorisation.py`, seven skips deleted, assertions untouched |
| 2 categoriser | `tests/unit/test_categorisation.py`, parametrised: `APPLE.COM/BILL` matches `APPLE`, `PINEAPPLE CAFE` does not; learned beats a longer starter; longest keyword wins in each tier; tie-breaks; merchant rule is exact, keyword rule is contains, both case and space insensitive; disabled starter skipped; no match gives none; repayment never categorised |
| 2 hand-categorised stays | `tests/unit/test_rules_service.py`: a `user` row is not moved by a later `recategorise_matching` or by a later import's rule; reviewed rows outside Other are not moved; rows in Other are moved even if reviewed; repayments untouched; the edited id is excluded |
| 3 import | `tests/unit/test_imports_service.py`: confirmed rows carry starter, learned and none; preview rows carry predicted categories; a rule learned between preview and confirm applies. Existing test `test_confirmed_rows_have_original_equal_effective_and_category_other` keeps passing |
| 4 drawer behaviour | `tests/unit/test_transactions_service.py` (`save_edit`: rule created, keyword vs merchant kind, blank keyword, unchanged category, JTO, re-teach updates the rule, unknown category, repayment not found, note kept or cleared); `tests/integration/test_transactions_routes.py` additions (fragment vs full page, 303 vs `HX-Redirect`, `next` allow-list, 400 and 404); `tests/integration/test_categorisation_browser.py` (Playwright: opens from the pencil, offer hidden until the category changes then shown, "Was: Other", Esc closes and focus returns, Save moves the sibling rows, no console or CSP errors; phone width 390 sheet fills the viewport and the row opens it) |
| 5 page | `tests/integration/test_categories_routes.py`: 13 categories in order with counts, starter and learned rows, match counts, newest highlighted, search, source filter, paging and clamping, empty state |
| 6 persistence | AT-037; `test_migrations.py` (model comparison, unique `(kind, value)`, FK actions, `starter_rule_setting` key and nullable override) |
| 7 starter file | `tests/unit/test_starter_rules.py`: loads, unique keys and keywords, upper case, known category keys, each default category used or not, every keyword free of a `.hygiene-denylist` term when that file exists (the test passes with no terms when it does not), the PRD's named merchants present |
| 8 security | `tests/integration/test_categories_routes.py` and `test_transactions_routes.py`: logged-out 303 to `/login` for each route, POST without CSRF is 403 (extend `test_csrf.py` list if it enumerates routes) |
| 9 screens | `tests/screens/test_screens.py` renders `transaction-edit` (history seeded, a fictional `CLIPPERS BARBER CO` row added, drawer opened, category changed so the offer shows) and `categories` (history seeded and two rules taught); compared by eye with the mockups, and by `factory/validate screens` producing both PNGs |
| 10 | `factory/validate all` |

## Risks

- **Existing tests may assume every import lands in Other.** Fixtures use `EXAMPLE ...`
  descriptions, which no starter rule matches, but `test_merchant`-style fixtures with real brand
  words would. Build runs the suite after slice 3 and adjusts only non-acceptance tests.
- **Renaming or deleting a default category (T011) must write `starter_rule_setting.category_id`
  overrides**, or starter rules pointing at that category go inactive. This is the PRD's "follow the
  user's choice" rule; recorded here so T011 plans for it. T011 also owns the `rules.py` move of
  learned rules on delete.
- **`Site.category_options()` needs one transaction** (it reads the drawer). T011's test
  `test_f04_added_category_is_available_everywhere` calls it before any import, so T011 will have to
  point the driver at its Add-rule picker (allowed: the driver may change how, not what it returns).
- **Match counts** are "transactions whose text matches the rule", independent of precedence, so a
  starter rule shadowed by a learned rule can still show a count. Computed in Python over distinct
  `(merchant, description)` groups; fine for 20,000 rows, revisit if descriptions are extremely varied.
- **Keyword rules use SQL ILIKE for re-categorisation but whitespace-collapsed matching for
  import**; double spaces inside a description could differ. The reader already collapses spaces,
  so this is not expected to bite.
- **The drawer needs JS for the offer to hide**; without JS the offer is always shown (harmless).
  No success toast is built (no flash mechanism exists yet); the rules page and list show the result.
- **Reuse of the mockup's fictional merchants** (FRESHWAY, METRO FUEL, STREAMBOX ...) is deliberately
  not done: starter rules ship to real users. The Categories screen therefore shows different rules
  from the mockup's rows; layout and components are what must match.
- Transactions imported before this task stay in Other / `none` (the feature is unreleased; there is
  no backfill). Users can teach merchants, which re-categorises them.

## Decisions

1. Learned rule values are stored upper-case and single-spaced with a unique `(kind, value)`;
   teaching the same merchant again updates that rule's category instead of adding a second rule.
2. A starter rule resolves its category as the `starter_rule_setting` override, else the default
   category's row by `name_key`; if neither exists the rule is inactive (never re-creates a deleted
   category, PRD F4 assumed rule).
3. The rule offer is the design standard's checked checkbox with an editable mono keyword input,
   and "Untick for Just this once" wording; the server reads `remember_rule` (absent means just
   this once). An unchanged keyword (against the merchant) makes a `merchant` rule, an edited one a
   `keyword` rule, and a blank one falls back to the merchant.
4. "Just this once" changes only that transaction: it neither creates a rule nor re-categorises
   others (PRD F4: "only that transaction changes").
5. Re-categorisation touches rows with the same merchant (and, for keyword rules, a description
   containing the keyword) that are not repayments, not `categorised_by = user`, and are unreviewed or
   in Other.
6. Repayments are never categorised (Other, `none`) and have no edit button or edit page.
7. Changing category or note does not set `edited` (that marker is for date, amount, type and
   merchant edits in T012).
8. A rule's match count is the number of transactions whose text matches it, independent of rule
   precedence; counted in Python over SQL-grouped `(merchant, description)` rows.
9. The rules list is 10 per page (as the mockup), Yours first (newest first) then starters by
   keyword, with `q` and `source` filters; `RULES_PAGE_SIZE` lives in `thresholds.py`.
10. The import preview shows each row's predicted category, computed at view time rather than stored,
    and confirm recomputes it.
11. Starter rules match the normalised description only, whole word, and contain no invented or
    local merchants (the mockups' fictional ones are not shipped).
12. Ties in the categoriser: longest keyword, then merchant-kind before keyword-kind, then lowest
    id (learned) or file order (starter).
13. The edit POST returns to a validated `next` (must start with `/transactions`, not `//`); HTMX
    gets `HX-Redirect` because a save can change many rows.
14. `Pagination` and its window helper move to `services/paging.py` so the rules page can reuse them
    (behaviour-preserving).
15. `Site.category_options()` reads the edit drawer of the newest transaction.
