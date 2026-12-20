# Task Plan — T011: Manage categories and rules

Task: T011
Run: RUN-2026-12-21-T011-PLAN
Date: 2026-12-21

## Goal

The user can add, rename, recolour, reorder and delete their own categories, and manage learned and starter rules, on the Categories & Rules page. History is never lost or silently rewritten. Deleting a category moves its transactions, learned rules and starter-rule overrides to a category the user picks. An edited rule only touches past transactions after an explicit "Yes".

## Acceptance Criteria

PRD acceptance tests turned on (delete the `@pytest.mark.skip` line only, in `tests/acceptance/test_f04_categorisation.py`):

- AT-039 `test_f04_added_category_is_available_everywhere`
- AT-040 `test_f04_category_names_are_unique_ignoring_case`
- AT-041 `test_f04_renaming_a_category_renames_it_everywhere`
- AT-042 `test_f04_deleting_a_category_moves_its_transactions_and_rules`
- AT-043 `test_f04_other_cannot_be_deleted_or_renamed`

Refined criteria:

1. **Add.**
   - The name is trimmed and must be 1 to 40 characters, otherwise `Category name must be 1 to 40 characters`.
   - It is unique ignoring case. A clash gives `A category called "<existing name as stored>" already exists`, so `groceries` gives `A category called "Groceries" already exists`.
   - A failed add shows the message on the page with status 400 and changes nothing.
   - The colour is a palette index 1 to 13, optional in the form. When omitted, or when the form is posted without JS, the server uses the pre-chosen one: the first unused index, else the least-used index (lowest index on a tie).
   - The new category appears at the end of the list but before Other. It appears in the transaction edit-drawer picker, the transactions filter and charts, and its colour class is `cat-<index>`.
2. **Rename and recolour.**
   - The same name rules apply. Changing only the case of its own name is allowed.
   - Transactions, learned rules, starter rules, the dashboard and past months show the new name and colour.
   - Starter rules that pointed at the category keep pointing at it after a rename. A later category created with a default's old name must not capture them.
3. **Other.** It cannot be renamed or deleted.
   - On the page its rename and delete controls are `disabled`, with the visible text `Other is used for transactions that don't match a rule`.
   - The server also refuses the rename, delete and move routes for it (400 with the same message).
4. **Delete.**
   - The delete page and dialog show `Move N transactions and M rules from "X" to: [<select>]`. Other is pre-selected, X is not offered, and N is the page's count. N is 1 and M is 1 are singular ("1 transaction", "1 rule").
   - M counts learned rules plus starter rules (default or overridden) that resolve to X.
   - Confirming moves, in one database transaction with a single commit: all transactions of X (repayments included), learned rules, and starter-rule resolution. Starter rules resolving to X get an override pointing at the target.
   - Budgets are removed through a documented no-op hook (the budget table arrives in M2). X is then deleted.
   - A target that does not exist or is X itself is refused (400, `Choose a category`) and nothing changes.
   - A deleted category is never re-created by a starter rule. Nothing in this task assumes Fees & Interest exists.
   - Any failure part-way leaves nothing moved.
5. **Reorder.**
   - Drag and drop reorders the categories and the order persists. It is used by the page, pickers and menus.
   - Other always stays last and is not draggable.
   - Without JS, and for keyboard and phone users, per-row "Move up" / "Move down" buttons do the same.
6. **Learned rules.**
   - Edit category and/or keyword (merchant or keyword text, upper-cased and single-spaced like `learn_rule`). Delete with a confirm dialog.
   - When the category or keyword changed, nothing is saved at first. The user is asked `Also re-categorise the N past transactions it matches?` with `Yes` and `No, only future imports` (singular "transaction" when N is 1).
   - N is exactly the number `recategorise_matching` would move.
   - **Yes** saves the rule and moves those transactions. **No** saves the rule and changes no transaction.
   - An edit that changes nothing saves nothing and asks nothing.
   - A keyword that collides with another rule is refused with `A rule for "<value>" already exists`. An empty keyword is refused with `Enter a merchant name or keyword`.
7. **Starter rules.** Each starter row has a Turn off / Turn on button. An off rule stays listed, muted with the "Off" tag, and no longer categorises future imports. History is untouched.
8. **Page.**
   - It matches `categories.png` at desktop and phone width (rename and delete icons per row, "can't delete" reason on Other, new-category field with Add, rule edit and delete icons, newest rule highlighted), apart from the budget inputs (M2) and the mockup's "Add rule" button (not in the PRD, see Decisions).
   - Edit and delete icon buttons have accessible names and are 44 px on phones.
9. **Browser tests.**
   - Drag-and-drop reorder persists after reload.
   - The delete dialog opens, Esc closes it, and focus returns to the trigger.
   - There are no CSP or console errors.
10. **Integration and unit tests.** Every route needs login and CSRF. Deleting to a vanished category is refused. An edited rule asks first and "No" changes no transaction. Unit tests cover the name rules and the move and re-categorise service.
11. `factory/validate all` passes.

## Design

### UI (`factory/design/screens/categories.png`, `factory/design/design.md`)

Frame, tokens, macros and `frame.html` are unchanged. Edit `templates/categories/index.html`.

**Categories card** (left, 5/12):

- Each row is `li[data-testid=category-row]` and keeps `data-colour="cat-N"`. Add `data-category-id`, `draggable="true"` (not for Other), and a drag handle with `aria-label="Drag to reorder <name>"`.
- Row content keeps `data-testid=category-name` (the driver reads this) and `category-count`, then four controls:
  - Move up and Move down: small icon buttons, each a `<form method=post action=/categories/{id}/move>` with a hidden `direction`.
  - `category-edit`: a link with `aria-label="Edit <name>"`, hx-get into `#drawer`, with `data-drawer-open`.
  - `category-delete`: a link with `aria-label="Delete <name>"`, hx-get into `#dialog`, with `data-dialog-open`.
- For Other, edit and delete are `<button disabled>` elements with the same test ids. Beside them is `<span data-testid="category-reason">Other is used for transactions that don't match a rule</span>`, also used as `title`, and visible text on phones too.
- Under the list: the add form. It has an input labelled "New category name" (maxlength 40), an Add button (secondary style), and a palette row. The palette is 13 radio swatches `cat-N` in `name="colour_index"` with the pre-chosen one checked and `aria-label` "Colour N". The footnote is `Deleting a category moves its transactions to Other.` A form error is an error hint under the input (danger text, PRD wording).
- Do not use `data-testid=category-name` or `category-row` anywhere else on the page or in the dialogs.

**Edit category drawer** (`categories/_edit_drawer.html` plus `edit.html` full page, using `macros/drawer.html`): fields Name and a palette radio group (current colour checked), footer Cancel / Save. Errors show under Name with status 400. Other is refused.

**Delete confirm** (`categories/_delete_dialog.html` plus a full page `delete.html` for no-JS and the driver):

- A native `<dialog data-modal>` with a title (`Delete "X"?`), the PRD sentence `Move N transactions and M rules from "X" to: [Other ▾]` (select `name="move_to"`, category colour dots as elsewhere), and the note `Its budget is removed.` only once budgets exist (omit now).
- Buttons: Cancel (secondary) and Delete (secondary with danger text, per the design standard).
- New macro `macros/confirm_dialog.html` wraps the `<dialog>` shell (title, close, labelled-by). It is used by the category delete and the rule delete.

**Rules card** (right):

- Header: the existing search and source form, unchanged.
- Each row gets `data-rule-id`/`data-rule-key`.
- Learned rows get `rule-edit` and `rule-delete` icon links, with `aria-label` "Edit rule <keyword>" / "Delete rule <keyword>".
- Starter rows get a `rule-toggle` button ("Turn off"/"Turn on") that posts `enabled=true|false` with hidden `next`.
- Keep the existing `rule-keyword`, `rule-category`, `rule-source`, `rule-matches` test ids and the `bg-ui-accent-soft` newest highlight.

**Rule edit drawer** (`categories/_rule_drawer.html` plus `rule_edit.html`):

- Fields: "Merchant or keyword" (mono input) and a category select (the `category_select` macro).
- First submit shows the confirmation state in the same drawer, in two steps:
  - Step 1 (no `confirmed` field): validate, then if changed render the question. The panel shows `Also re-categorise the N past transactions it matches?` and the hidden fields `category_id`, `keyword`, `confirmed=1`.
  - Step 2 buttons: `<button name="recategorise" value="yes">Yes</button>` and `<button name="recategorise" value="no">No, only future imports</button>`.
- Success redirects to the `next` URL (303, or `HX-Redirect` for HTMX, as T009's drawer does).

**Rule delete dialog** (`categories/_rule_delete_dialog.html` plus a full page): `Delete the rule for "<keyword>"? Transactions already categorised keep their category.` with Cancel and Delete.

**Phone.** Single column. Rule rows stay cards. Controls are at least 44 px. Nothing overflows horizontally.

**JS** (`web/static/js/app.js`; no inline script or style, so the CSP holds; document each hook in a comment as the file does):

- **Dialogs.**
  - `#dialog` is an empty container in `index.html`.
  - After an HTMX swap into it, `dialog[data-modal]` is opened with `showModal()`.
  - `[data-dialog-open]` records the opener (like `drawerOpener`).
  - The dialog `close` event (Esc, Cancel via `[data-dialog-close]`, backdrop) empties `#dialog` and focuses the opener.
  - The existing drawer code is untouched, and the drawer `keydown` handler must ignore Escape while a modal dialog is open.
- **Reorder.**
  - `ul[data-reorder-list]` with `li[draggable=true]` handles `dragstart`, `dragover`, `drop` and `dragend`.
  - It moves the `li` before or after the hovered one, never below Other (Other has no `draggable` and no drop target after it).
  - On drop it fills `form[data-reorder-form]` with one hidden `category_id` per `li` in DOM order and calls `requestSubmit()`. The server redirects (303) back.
  - The reorder form sits next to the list and carries `csrf_token`.
- **Palette.** Radios are plain HTML and need no JS.

### HTTP routes and forms (all POST routes covered by the CSRF middleware; all routes need login)

| Method and path | Purpose | Success | Error |
|---|---|---|---|
| `GET /categories` | page (existing) | 200 | |
| `POST /categories` | add: `name`, `colour_index?` | 303 `/categories` | 400 page with message |
| `GET /categories/{id}/edit` | edit drawer or page | 200 | 404 unknown |
| `POST /categories/{id}/edit` | rename and recolour: `name`, `colour_index` | 303 (HTMX: `HX-Redirect`) | 400 re-render with message |
| `GET /categories/{id}/delete` | confirm dialog or page | 200 | 404 unknown, 400 for Other |
| `POST /categories/{id}/delete` | `move_to` | 303 | 400 (unknown or self target, Other) |
| `POST /categories/{id}/move` | `direction=up|down` | 303 | |
| `POST /categories/reorder` | repeated `category_id` | 303 | |
| `GET /categories/rules/{id}/edit` | rule drawer or page | 200 | 404 |
| `POST /categories/rules/{id}/edit` | `category_id`, `keyword`, `confirmed?`, `recategorise?` | 303 or question state (200) | 400 |
| `GET /categories/rules/{id}/delete` and `POST` | confirm and delete a learned rule | 303 | 404 |
| `POST /categories/rules/starter/{key}/enabled` | `enabled=true|false` | 303 | 404 unknown key |

- All redirects carry a validated `next` (must start with `/categories`, no `//`, printable, no backslash, as `_safe_next` in `routes/transactions.py`), else `/categories`.
- Declare the `/categories/rules/...` and `/categories/reorder` routes before the `/categories/{category_id}/...` ones, and type the ids as `int`.
- A bad non-numeric id gives 404, not 422.
- Rule routes live in a new `web/routes/rules.py` (router included in `app.py`). Category routes stay in `web/routes/categories.py`. Both share a small `_render_page` helper (extract the context building from `categories_page`) so error re-renders show the full page.

### Data model

No schema change and no Alembic revision. The existing columns suffice:

- `category.sort_order` and `category.colour_index`.
- `starter_rule_setting.category_id` is used as the "pin" override. It already exists; FK `SET NULL` stays but is never relied on, because we repoint it before delete.
- `learned_rule.category_id` is `RESTRICT`, so rules move before the delete.
- `transaction.category_id` is `RESTRICT`, so transactions move before the delete.

### Domain additions (`domain/`)

- `domain/thresholds.py`: `CATEGORY_NAME_MAX_LENGTH = 40` (PRD F4 "1–40 characters") and `CATEGORY_COLOUR_COUNT = 13` (the 13 `--chart-N` tokens, design standard).
- `domain/categories.py`: `clean_category_name(text) -> str` (trim, raise `CategoryNameError` outside 1 to 40) and `choose_colour_index(used: Sequence[int]) -> int` (first unused index, else least-used, lowest index on a tie).
- `domain/errors.py` (messages are user-facing, PRD wording):
  - `CategoryNameError`: `Category name must be 1 to 40 characters`
  - `DuplicateCategoryError(existing_name)`: `A category called "<name>" already exists`
  - `OtherProtectedError`: `Other is used for transactions that don't match a rule`
  - `RuleNotFoundError`: `That rule doesn't exist`
  - `RuleValueError`: `Enter a merchant name or keyword`
  - `DuplicateRuleError(value)`: `A rule for "<value>" already exists`
  - `UnknownCategoryError` is reused for a bad target (`Choose a category`).

## Approach

Extend the existing services and repositories (T009 pattern). Services take a `Session`, return frozen dataclasses, and commit once at the end. Routes only parse input, call one service and render. No business rules in routes or templates.

**Starter-rule pinning (the subtle part).** `_resolve_starters` resolves a starter rule's category as the override, else the default category found by the default's lower-cased name. That breaks on rename and delete: a renamed `Groceries` would no longer be found, and a re-created `Groceries` would be captured.

- Add `pin_starter_rules(session, from_id, to_id)` in `services/rules.py`. It upserts a `StarterRuleSetting(category_id=to_id)` for every starter rule that currently resolves to `from_id`, keeping its `enabled` flag.
- Rename calls it with the same id (`pin_starter_rules(id, id)`) before changing the name, so the rule follows the row by id.
- Delete calls it with the target.
- Pinning happens in the same unit of work, so it is atomic with the move.

**Services**

`services/categories.py` (new public functions; existing ones stay):

- `add_category(session, name, colour_index | None) -> CategoryRow`: validate, check uniqueness on `name_key`, choose a colour, insert before Other (`sort_order` = Other's, Other bumped to the end), commit.
- `update_category(session, id, name, colour_index)`: refuse Other, validate, check uniqueness excluding self, pin starters, set `name`, `name_key`, `colour_index`, commit.
- `delete_prompt(session, id) -> DeletePrompt(name, transaction_count, rule_count, targets: list[CategoryChoice], other_id)`. `rule_count` is learned plus resolved starter rules.
- `delete_category(session, id, move_to_id)`:
  - Refuse Other, an unknown target or a self target (before touching anything).
  - Run the moves: transactions (`UPDATE ... WHERE category_id = id`, all types), `learned_rule`, pin starters, then `_remove_budgets(session, id)`, then delete the row.
  - The hook is `_remove_budgets`, a documented no-op: "M2 (budgets) deletes this category's budget rows here, in the same transaction".
  - One `session.commit()`. `except SQLAlchemyError: session.rollback(); raise` (so a mid-way failure leaves nothing half moved).
- `reorder_categories(session, ordered_ids)`: renumber `sort_order` 1..n in the given order for known non-Other ids, then any missing non-Other ids in their old order, then Other last. Unknown ids are ignored.
- `move_category(session, id, direction)`: swap with the neighbour among non-Other categories (a no-op at the ends).

`services/rules.py`:

- `RuleView` gains `rule_id: int | None` and `starter_key: str | None`.
- New functions:
  - `get_learned(session, id) -> LearnedRuleDetail`
  - `preview_rule_edit(session, id, *, category_id, keyword) -> RulePreview(changed, kind, value, past_matches)`
  - `save_rule_edit(session, id, *, category_id, keyword, recategorise) -> int` (moved)
  - `delete_learned_rule(session, id)`
  - `set_starter_enabled(session, key, enabled)`
- Kind logic: an unchanged value keeps its kind. A changed value becomes a `keyword` rule, normalised with `normalise_text` and capped at `MAX_RULE_VALUE_LENGTH` as in `learn_rule`. Collision on `(kind, value)` with another rule gives `DuplicateRuleError`.
- `past_matches` uses a new dry-run `transaction_queries.count_recategorisable(...)` that shares one conditions builder with `recategorise` (refactor `db/repositories/transactions.py` so the count and the update cannot drift).
- **Yes** calls the existing `recategorise_matching(..., exclude_id=None)`. **No** only saves the rule.
- Nothing is changed before step 2.

`db/repositories`: add `move_category(session, from_id, to_id) -> int` to `transactions.py`, and `move_learned`, `count_learned(session, category_id)`, `set_starter(session, key, enabled, category_id)` to `rules.py`.

**Rename and charts.** Reports and the transactions list join on `category.id` and read name and colour at query time, so renames follow automatically. No caching to invalidate.

**Frontend.** Native `<dialog>` for confirmations (accessible, Esc built in) and the existing HTMX drawer for edit forms (consistent with T009). The no-JS path is the full-page forms, which is also what the `Site` driver uses.

**Driver (`tests/support/site.py`, all through HTTP like the rest of `Site`)**

- `category_colours()`: the `data-colour` of each `category-row`, as `{name: "cat-N"}`.
- `add_category(name)`: GET `/categories`, then POST with that page's csrf token. Returns the visible page text, which carries the error message on a 400.
- `rename_category(old, new)`: read the id from `data-category-id`, GET the edit page, POST name plus the current colour. Returns the page text.
- `delete_category_prompt(name)`: `visible_text` of `GET /categories/{id}/delete`.
- `delete_category(name, move_to=...)`: GET the delete page, POST `move_to` by option label (via `select_options`), follow redirects. Returns the page text.
- `category_controls(name)`: from the row, `can_rename = "disabled" not in category-edit.attrs`, `can_delete` likewise, `reason` from `category-reason`.
- The docstring contract in each stays what it already says.
- Update the module's "pending" header comment only if it becomes inaccurate.

## Slices

1. **Domain.** Add the thresholds, `clean_category_name`, `choose_colour_index` and the new error classes. Unit tests.
2. **Repositories.** Add the category move, learned-rule move and count, starter upsert, and the shared recategorise conditions plus `count_recategorisable`. Cover the `recategorise` refactor with the existing T009 tests.
3. **Category services.** `add_category`, `update_category`, `delete_prompt`, `delete_category` (with the budget hook and rollback), `reorder_categories`, `move_category`, and `pin_starter_rules` in `services/rules.py`. Unit tests against the `db_session` fixture.
4. **Category routes and templates.** Add form, edit drawer and page, delete dialog and page, move and reorder routes, the disabled Other controls, and the `confirm_dialog` macro. Extract `_render_page`. Integration tests.
5. **Rule services.** `RuleView` ids, `get_learned`, `preview_rule_edit`, `save_rule_edit`, `delete_learned_rule`, `set_starter_enabled`. Unit tests.
6. **Rule routes and templates.** `web/routes/rules.py`, the rule drawer with the two-step confirmation, the rule delete dialog, the starter toggle, and row controls in `index.html`. Include the router in `app.py`. Integration tests.
7. **JS.** Dialog open and close with focus return, drag-and-drop reorder, and Esc not double-handled with the drawer. Browser tests.
8. **Driver and acceptance.** Implement the six `Site` methods and delete the five `skip` decorators (nothing else in those tests).
9. **Polish.** Update `test_the_page_header_and_the_unbuilt_controls`. Run `factory/validate screens` and compare `factory/screens/categories.png` and a phone render against the mockup. Then run `factory/validate all`.

## Test Plan

**Acceptance (AT-039 to AT-043).** The five tests in `tests/acceptance/test_f04_categorisation.py` run unchanged through the `Site` driver. They prove criteria 1, 2, 3 and 4 end to end (including past months on the dashboard and learned rules following a rename or delete).

**Unit, domain (`tests/unit/test_category_names.py`).** Table-driven:

- Name rules: trimming, `""` and whitespace-only are rejected, a 40-character name is accepted and 41 is rejected, and non-ASCII works.
- `choose_colour_index`: all unused, gaps, all used (cycles to the least-used), tie goes to the lowest.

**Unit, services (`tests/unit/test_categories_service.py` and additions to `tests/unit/test_rules_service.py`).**

- Add: case-insensitive duplicate with the stored name in the message, a new category sorted before Other, the colour is pre-chosen and an explicit colour is honoured, an invalid colour is refused.
- Rename:
  - Case-only rename of itself is allowed and a duplicate is refused.
  - Other is refused.
  - A starter rule pinned before rename still categorises after it, and a new category named with the old default name does not capture the starter rule.
- Delete, move and re-categorise:
  - Counts in the prompt, including repayments excluded from the displayed N but moved.
  - Transactions, learned rules and starter resolution all move and the category is gone.
  - Starter pinning survives a later re-creation of the deleted name.
  - An unknown or self target and Other are refused with no change.
  - Exactly one commit (an `after_commit` event listener counts them).
  - A `SQLAlchemyError` raised in `before_commit` leaves every transaction and rule unmoved (rollback).
  - Nothing breaks when Fees & Interest is deleted.
- Reorder and move: ordering persists, Other stays last, unknown ids are ignored, missing ids are appended, up and down at the ends are no-ops.
- Rules:
  - `preview_rule_edit` returns the same N that `save_rule_edit(recategorise=True)` moves.
  - **No** changes no transaction but saves the rule.
  - An unchanged edit reports `changed=False`.
  - Kind and normalisation, collision, empty value.
  - Hand-categorised and reviewed transactions are never moved.
  - Toggling a starter rule keeps its pinned category and an unknown key is refused.

**Integration (`tests/integration/test_categories_manage_routes.py`).**

- Every new GET and POST route redirects to `/login` when logged out. Every POST returns 403 without a CSRF token (mirror `test_csrf.py`).
- Add:
  - A duplicate returns 400 with the PRD message and shows the page.
  - A name that is too long returns 400.
  - Success redirects (303) and shows the category.
- Edit and delete pages return 200 as a page, and as a fragment with `HX-Request`.
- Delete:
  - To a category that no longer exists (delete it first, then post the stale id) returns 400 and nothing moves.
  - The Other routes return 400.
  - A self target is refused.
- Reorder persists. A hostile `next` falls back to `/categories`.
- Rule edit: step 1 returns the question with N and changes nothing. **Yes** moves exactly N. **No** saves the rule and moves none (assert transaction categories before and after). An unchanged edit redirects without asking. Starter toggle works, and an unknown rule id or key gives 404.
- The updated `test_categories_routes.py` still passes (`Add rule` and `Budget` stay absent).

**Browser (`tests/integration/test_categories_browser.py`, `@pytest.mark.browser`, `live_server` and `page` fixtures, role and text locators).**

- Drag-and-drop reorder: drag one row onto another with `drag_to`, then reload and assert the new order. Other stays last.
- The delete dialog opens with the PRD sentence and Other pre-selected. Esc closes it, `#dialog` is empty and focus is back on the trigger link. Cancel does the same, and confirming moves the rows.
- The rule edit drawer shows the question after a category change, and Esc closes it with focus returned.
- At width 390 there is no horizontal scroll and the new controls are at least 44 px.
- No console or CSP errors in any of these.

**Screens.** The existing `categories` entry in `tests/screens/test_screens.py` renders the page. Check the output against `categories.png`, and the phone layout manually.

**Gate.** `factory/validate all` (lint including import-linter and bandit, mypy strict, build, test).

## Risks

- **Starter-rule resolution.** Resolving a default's category by lower-cased name is fragile once users rename and delete. Mitigated by pinning (see Approach) with explicit unit tests for rename then re-create and for delete then re-create. If the pinning is skipped for any path (for example, a category created with a default's name before any rename), a starter rule can silently attach to the wrong category.
- **Native drag-and-drop.** It is unavailable to touch and needs testing in Chromium. The up/down buttons are the fallback and are part of the page, not an afterthought. Playwright `drag_to` should work with HTML5 DnD but may need explicit mouse steps in `--single-process` sandbox runs.
- **Two modal layers.** The existing drawer `keydown` and the new dialog both see Escape. The drawer handler is guarded so Esc only closes the topmost layer and focus returns once.
- **Count drift.** The N in "Also re-categorise N" must equal the number actually moved, or the user is misled. A shared conditions builder and a unit test assert equality. Rows previously moved by the old rule but since reviewed are not moved again (documented by the same conditions that T009 uses).
- **Repayments.** The displayed category count excludes repayments but they hold a `category_id` (RESTRICT), so the delete moves every row regardless of type.
- **Atomicity.** SQLite DDL and the single commit are fine, but a route that catches `SpendTrackerError` must not commit partial state. Services validate before any write.
- **Existing test.** `test_the_page_header_and_the_unbuilt_controls` asserts that `can't delete` is absent. It is a non-acceptance test and is updated deliberately in Slice 9.
- **Name clash with testids.** The driver reads `category-name` and `category-row`. Reusing those ids in dialogs or drawers would break `site.categories()`.

## Decisions

1. **Starter rules are pinned by id (override rows) on rename and delete.** The PRD says rules follow the user's choice and never re-create a category, and name-key resolution cannot do that on its own.
2. **New categories are inserted before Other, and Other is always last and not draggable.** The mockup shows Other last, and Other is the fallback, so it should stay put. The PRD is silent.
3. **Palette is 13 swatches (the existing `cat-1` to `cat-13`).** A new category gets the first unused index, else the least-used (lowest on a tie). The PRD says "cycles"; least-used spreads colours more evenly.
4. **The rule question is always asked when the category or keyword changed, even for N = 0.** The PRD says "always asks". The wording is singular when N is 1.
5. **The question is a stateless second step; nothing is saved before it.** Saving first and asking after would leave a half-applied edit if the user closes the drawer.
6. **"Yes" reuses `recategorise_matching` (T009 rules): it never moves hand-categorised or reviewed-and-categorised transactions.** N is counted with the same conditions through a shared builder.
7. **An edited learned rule whose text changed becomes a keyword rule.** A merchant rule is an exact merchant match, so a changed text can only sensibly mean "description contains".
8. **Confirmations use a native `<dialog>` loaded by HTMX, with a full-page fallback.** This gives Esc and focus handling for free and keeps the no-JS path working (the driver uses it).
9. **Up/Down move buttons accompany drag and drop.** HTML5 drag-and-drop does not work by touch or keyboard, and the design requires 44 px touch targets and keyboard reachability.
10. **The mockup's "Add rule" button is out of scope.** The PRD defines rules as learned from edits or shipped, with edit and delete only. The existing test keeps `Add rule` absent. Merchant aliases stay with T012.
11. **No Alembic revision.** Existing columns cover everything (`sort_order`, `colour_index`, `starter_rule_setting.category_id`).
12. **Delete does `move_to` validation before any write, and the budget removal is a documented no-op hook `_remove_budgets` in `services/categories.py`.** M2 fills it in.
13. **Duplicate-name message uses the stored name of the clashing category.** `groceries` gives `A category called "Groceries" already exists`, as the PRD example shows.
14. **New route modules:** the rule routes go in `web/routes/rules.py`. The categories route module stays focused on categories, and both are included in `app.py`.
