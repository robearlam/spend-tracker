# Task Plan — T012: Edit and delete transactions, merchant aliases

Task: T012
Run: RUN-2026-12-21-T012-PLAN
Date: 2026-12-21

## Goal

The user can correct any transaction's date, amount, type, merchant name, category and note from the edit drawer, see an `Edited` marker with the original imported values, revert to them, and delete the transaction after confirmation. Reports use the edited values while duplicate detection keeps using the `original_*` columns. Renaming a merchant asks `Rename all N transactions from X, and future ones, to "Y"?`; Yes stores a `merchant_alias` that renames past transactions, applies to future imports, and makes learned merchant rules follow the new name. Aliases are listed, with a delete button, on the Categories & Rules page.

## Acceptance Criteria

- [ ] AT-045 to AT-049 are enabled by deleting only their `@pytest.mark.skip` decorators in `tests/acceptance/test_f08_editing.py` (the first five tests, in file order; the sixth, import deletion, is T013's). Assertions and inputs are not touched. They are:
  - AT-045 `test_f08_editing_date_and_amount_moves_spend_between_months`: editing a $55.35 purchase on 01/11/2026 to $45.35 on 30/10/2026 gives November `$38.00` and October `$129.60`; the row shows `Edited` and its original text contains `01/11/2026` and `$55.35`.
  - AT-046 `test_f08_reimport_after_editing_finds_duplicates_and_keeps_edits`: re-uploading the statement shows `0 to import`, 7 duplicates; the edited row is still edited at `$45.35`.
  - AT-047 `test_f08_renaming_a_merchant_renames_past_and_future_transactions`: the question text contains `Rename all 2 transactions from EXAMPLE PROVIDORE` and `and future ones, to "Hilltop Deli"?`; after Yes every PROVIDORE row, the top-merchants list and a later `SQ *EXAMPLE PROVIDORE HILLTON` import show `Hilltop Deli`.
  - AT-048 `test_f08_just_this_transaction_renames_only_one`: only the edited row changes, and a later import keeps `EXAMPLE PROVIDORE`.
  - AT-049 `test_f08_deleting_a_transaction_removes_it_from_totals`: gone from the list, November total `$38.00`.
- [ ] The drawer (date, amount, type, merchant, category, note; description read-only), the `Edited` marker with the original values and "Revert to original", the rename question and the delete confirmation follow `transaction-edit.png`, `transactions.png` and `transactions-phone.png` in layout, components and states, at desktop and phone width (the drawer is a full-screen sheet on phones).
- [ ] Editing never writes `original_*` columns. `edited` is set when a save changes date, amount, type or merchant of that transaction. Revert restores date, amount, type and merchant (re-derived from the description, no alias) and clears `edited`.
- [ ] Amount, date, merchant and type validation (see Design) refuses bad input with a message beside the field, status 400, and changes nothing.
- [ ] Alias behaviour: Yes renames every transaction whose merchant matches (case-insensitively), stores or updates the alias, re-points aliases that targeted the old name, and rewrites a learned merchant rule keyed on the old name to the new name (merging into an existing rule on a clash). Just this transaction touches only that row and stores nothing. A later import applies the alias before categorisation, so a learned rule keyed on the new name still fires.
- [ ] Delete removes any transaction (repayments included) after confirmation; re-importing its statement brings it back (it is no longer in the originals table, so it is not a duplicate).
- [ ] Repayments are now editable (type can change both ways); changing type moves a transaction in or out of spend.
- [ ] Categories & Rules lists merchant aliases (from name, to name) each with a Delete button; deleting removes only the alias.
- [ ] Unit tests: edit and revert round trip; type change moves a transaction in or out of spend; a rename with an alias applies to a later import; rename followed by a learned-rule lookup.
- [ ] Integration tests: every new route needs login and CSRF; amount zero, negative or not a number is refused with a message; a date outside the sane range is refused.
- [ ] A browser test covers the drawer (Esc closes it, focus returns to the opening row control) and the rename dialog (Esc closes the dialog only).
- [ ] `factory/validate all` passes (lint, typecheck, build, test, screens).

## Design

### UI

Mockups: `factory/design/screens/transaction-edit.png` (desktop drawer), `transactions.png`, `transactions-phone.png`. The mockup predates the new fields; add them in the same style (design standard "Transaction edit" row).

**Edit drawer** (`transactions/_edit_form.html`, shared with the full page `edit.html`). Top to bottom, inside the existing drawer shell and sticky footer:
1. Summary card (surface-muted): description in mono, read-only; date · type; amount (as today). When `view.edited`: `Edited` tag (info), then a muted line `data-testid="original"`: `Original: 01/11/2026 · $55.35 · Purchase · EXAMPLE WINE CELLARS` (date via `date` filter, amount via `money`, refunds with the minus sign), and a ghost button `Revert to original` (`<button type="submit" formaction="/transactions/{id}/revert" hx-post=...>`, same hidden fields).
2. Two-column row (one column under 768 px): `Date` (`<input type="date" name="date">`, ISO value) and `Amount` (`<input type="text" inputmode="decimal" name="amount">`, major units with the currency's usual two decimals, e.g. `45.35`; positive; hint "Enter the amount as a positive number").
3. `Type` select (`name="type"`: Purchase, Refund, Repayment).
4. `Merchant name` text input (`name="merchant"`, hint "Renaming asks whether to rename every transaction from this merchant").
5. Category select + rule offer (unchanged from T009; the offer still appears only after the category changes and is ignored when the saved type is repayment).
6. Note (unchanged).
7. Footer: left `Delete` (secondary button, danger text, opens the delete dialog), right `Cancel` and primary `Save`. All controls 44 px on phones.
Each of Date, Amount, Merchant shows its error as the field's error hint (danger colour, PRD-style wording below). Hidden fields: `csrf_token`, `next`, `note_included=1`, `details_included=1`.

**Rename question** — a native modal `<dialog data-modal>` (use `macros/confirm_dialog.html`) rendered inside the `<form>` in the drawer response, status 200, nothing saved. Title (one text node, so the driver reads it): `Rename all 14 transactions from EXAMPLE PROVIDORE, and future ones, to "Hilltop Deli"?` (singular form when N is 1: `Rename the transaction from X, and future ones, to "Y"?`). Buttons: primary `Yes` (`name="rename" value="all"`), secondary `Just this transaction` (`value="one"`), and a `Cancel` link that closes the dialog and returns to the form. In the plain-page (no JS) render the dialog carries the `open` attribute so it shows inline.

**Delete confirmation** — `GET /transactions/{id}/delete` returns the confirm dialog (HTMX fragment into `<div id="dialog">`, full page otherwise), mirroring the category delete dialog: title `Delete this transaction?`, body shows description, date and amount and says `This can't be undone. Importing the statement again brings it back.`, buttons `Cancel` and danger `Delete`. The Transactions page already holds `<div id="dialog">`; add it to the list template and to the full edit page if missing.

**Transactions list** (`transactions/index.html`): the pencil shows for repayments too; an edited row keeps the `Edited` tag and gains the `data-testid="original"` line under the description (desktop and phone card), muted 12 px.

**Categories & Rules** (`categories/index.html`): a new "Merchant aliases" card under the Rules card (same card style and phone behaviour): each row `FROM → To name` (from in mono, to as stored), and a Delete button (a POST form with CSRF, `aria-label="Delete alias FROM"`, 44 px on phones). Empty state line: `No merchant aliases yet. Renaming a merchant to rename future imports too creates one.`

**Behaviour in `static/js/app.js`** (no inline script, no `style=`): after an HTMX settle, a `dialog[data-modal]` that sits inside `#drawer` and is not open is opened with `showModal()`; when such a dialog closes it is removed (not by emptying `#dialog`) and focus goes to the control that opened it, or the form's Merchant input for the rename question. Existing handling already leaves Escape to an open modal.

### HTTP routes (all in `web/routes/transactions.py` unless noted; POSTs sit behind CSRF and login)

| Route | Purpose |
|---|---|
| `GET /transactions/{id}/edit?next=` | existing; now also serves repayments |
| `POST /transactions/{id}/edit` | save. Form: `csrf_token`, `next`, `note_included`, `details_included`, `date`, `amount`, `type`, `merchant`, `category_id`, `remember_rule`, `rule_keyword`, `note`, optional `rename` (`all` or `one`). Success: HTMX `HX-Redirect` to the safe `next`, else 303. Validation error: 400, re-rendered form with `error`/field errors and the user's values. Merchant changed and no `rename`: 200 with the rename question, nothing saved |
| `POST /transactions/{id}/revert` | revert, same redirect behaviour |
| `GET /transactions/{id}/delete?next=` | confirmation dialog (fragment or page) |
| `POST /transactions/{id}/delete` | delete, redirect to safe `next` |
| `POST /categories/aliases/{id}/delete` (`web/routes/categories.py`) | delete an alias, redirect to the Categories page (`next` through `safe_next`) |

Posts without `details_included` (T009's category and note only) keep working unchanged. Unknown ids answer 404.

### Data model

New table `merchant_alias` (one Alembic revision, autogenerate then review; down-revision is the current head):

| column | type | notes |
|---|---|---|
| `id` | integer PK | |
| `source_key` | `String(255)`, unique, not null | merchant name upper-cased, spaces collapsed (`normalise_text`) |
| `target_name` | `String(255)`, not null | the name as the user typed it |
| `created_at` | `UtcDateTime`, not null | |

`Transaction` is unchanged (`original_*` stay untouched; `edited` already exists). Model class `MerchantAlias` in `db/models.py`; the migration comparison test must pass.

### Messages (new `SpendTrackerError` subclasses in `domain/errors.py`)

`InvalidTransactionError(field_errors: dict[str, str])` (like `InvalidAccountDetailsError`) with keys `date`, `amount`, `merchant`, `type` and these texts: `Enter a valid date`, `Date is out of range`, `Enter an amount greater than zero`, `Amount is too large`, `Enter a merchant name` (also for over 255 characters: `Merchant name must be 1 to 255 characters`), `Choose a type`. `AliasNotFoundError`: `That alias doesn't exist`.

### Thresholds (`domain/thresholds.py`, each with a PRD or assumed comment)

`TRANSACTION_DATE_MIN = date(2000, 1, 1)`, `TRANSACTION_DATE_FUTURE_DAYS = 366`, `MAX_AMOUNT_MINOR = 999_999_999`, `MERCHANT_NAME_MAX_LENGTH = 255`.

## Approach

Keep the existing layering: pure rules in `domain/`, one unit of work per service function, SQL in repositories, routes parse and render.

1. **Domain.**
   - `domain/money.py`: `parse_amount_minor(text) -> int | None` accepting `45.35`, `1,234.5`, `1234` (optional thousands commas, at most two decimals, optional currency symbol is not accepted), returning None for blank, non-numeric, zero or negative text.
   - `domain/transaction_edit.py` (new): `ValidatedEdit(date, amount_minor, type, merchant)` and `validate_edit(date_text, amount_text, type_text, merchant_text, today) -> ValidatedEdit`; collects all field errors and raises `InvalidTransactionError`.
   - `domain/merchant.py`: `merchant_key(name)` (upper, collapsed; reuse `normalise_text`) and `apply_alias(merchant, aliases: Mapping[str, str]) -> str`.
2. **Data.** `MerchantAlias` model and migration. `db/repositories/merchants.py` (new): load all aliases, find by key, upsert, delete, re-point aliases by target, count and rename transactions by `func.upper(Transaction.merchant) == key`. In `db/repositories/transactions.py`: `TransactionRecord` gains `original_date`, `original_amount_minor`, `original_type`; `get_editable` is generalised to `get_transaction` (any type; keep a thin `get_editable` name if existing callers need it); `_recategorise_conditions` compares `func.upper(Transaction.merchant) == value` so merchant rules still match mixed-case alias names; add `delete_transaction`.
3. **Services.**
   - `services/merchants.py` (new): `rename_all(session, clock, from_merchant, to_merchant) -> int` (no commit: upserts the alias keyed on `merchant_key(from)`, deletes a reverse alias keyed on the new name unless it is the same key, re-points aliases whose target was the old name, renames matching transactions, rewrites a learned `merchant` rule from the old value to `normalise_text(new)` or deletes it when a rule with the new value already exists), `count_for_merchant`, `list_aliases`, `delete_alias` (commits; `AliasNotFoundError`), `load_alias_map`.
   - `services/imports.py` `_classify`: load the alias map once, `apply_alias` to each fresh row's merchant before `categoriser.assign`, and keep the aliased merchant on the row (preview and confirm then agree).
   - `services/transactions.py`: `EditView` gains `date_text`, `amount_text`, `edited`, `original` (date, amount, type, merchant derived by `normalise_merchant(original_description)`); `TransactionRow` gains `original` for the list; `save_edit` gains optional `details: EditDetails | None` (raw strings) and `rename: str | None`, and returns `SaveResult` with `renamed`. Order inside one unit of work: validate everything (field errors, unknown category) → if merchant changed and `rename` is None raise `RenameNeedsAnswer` (carries current, new, count; nothing changed) → apply date, amount, type, merchant (set `edited`) → type consequences (into repayment: Other, `categorised_by none`, no rule; out of repayment and not user-categorised: re-run `load_categoriser().assign`) → `rename_all` when `rename == "all"` → category/note/rule logic as T009 (using the new merchant) → one commit. New `revert_edit(session, id)` and `delete_transaction(session, id)`, each one commit, `TransactionNotFoundError` for a missing id. Logs carry ids and counts only.
4. **Web.** Extend the edit routes as in Design; refactor `_render_edit` to take one `EditFormValues` object (date, amount, type, merchant, category, note, keyword, remember, field errors, rename question) instead of loose arguments. Categories route passes `aliases` to the template and gains the alias delete POST.
5. **Driver.** Complete `tests/support/site.py`: `edit_transaction` reads the form's current values (`form_value`/`select_options`), overrides what the arguments give (`date_` as ISO, `amount`, `kind` via the type select label, `merchant`), posts `details_included=1`, and posts `rename=all|one` from `rename_all` (error if a merchant is given without `rename_all`); `rename_merchant_prompt` posts the form with the new merchant and no answer and returns the page text; `delete_transaction` GETs the delete page, posts its form (CSRF from the page); `TxRow.original` is filled from `data-testid="original"` in `_listed_rows`. Contracts (return types) stay as documented.

Why this approach: the alias is applied in the one place both preview and confirm share, so there is no second code path; revert needs no new columns because every original but the merchant is stored and the merchant is a pure function of the description; a dialog inside the drawer response avoids new routes and out-of-band swaps.

## Slices

1. **Domain and constants.** Thresholds, `parse_amount_minor`, `validate_edit`, `merchant_key`/`apply_alias`, new errors, with unit tests (table-driven: zero, negative, `abc`, `1,234.5`, three decimals, date bounds with a `FakeClock` date, blank merchant, alias case-insensitivity).
2. **Alias storage.** `MerchantAlias` model, Alembic revision, `db/repositories/merchants.py`, the upper-case merchant-rule comparison; migration/model comparison test; repository tests on an in-memory session.
3. **Merchant service and import hook.** `services/merchants.py`, alias application in `imports._classify`; unit tests: alias applies to a later import, learned rule keyed on the new name fires, rule follows rename, chained rename re-points aliases, reverse rename removes the loop, case-only rename.
4. **Transaction service.** Extended `save_edit`, `RenameNeedsAnswer`, `revert_edit`, `delete_transaction`, repayments editable; unit tests: edit/revert round trip, type change in and out of spend (dashboard spend helper or `count_and_spend`), validation errors change nothing, `original_*` never written, delete then re-import not a duplicate.
5. **Routes and templates.** Edit form fields and errors, rename dialog, revert and delete routes and dialog, list rows (pencil for repayments, original line), aliases card and delete route, `app.js` dialog-in-drawer hook. Integration tests per route. Update T009 tests that assert a repayment has no edit page.
6. **Driver and acceptance.** Finish the `Site` methods, delete the five skip decorators, run the acceptance module.
7. **Browser, screens, validation.** Browser test, check `factory/screens/transaction-edit.png` and `transactions*.png` against the mockups (desktop and phone), then `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-045 to AT-049 | the five enabled tests in `tests/acceptance/test_f08_editing.py`, through the completed `Site` driver |
| Validation: amount, date, merchant, type | `tests/unit/test_transaction_edit.py` (domain, parametrised); `tests/integration/test_transactions_edit_routes.py` posts `0`, `-5`, `abc`, `1.234`, `99999999999`, a date of `1999-12-31`, a far-future date, a blank merchant: each answers 400 with the message and leaves the row unchanged |
| Edit/revert round trip | unit test: edit all four fields, assert `original_*` unchanged and `edited`; revert, assert fields equal the originals and `edited` false; category and note kept |
| Type moves a transaction in or out of spend | unit test over `count_and_spend` / monthly totals: purchase → repayment drops spend and sets Other; repayment → purchase adds it and categorises by rules; refund ↔ purchase flips the sign |
| Alias on a later import | unit test: rename-all, then `preview_import`/`confirm_import` a statement whose description normalises to the old name gives the new merchant |
| Rename then learned-rule lookup | unit test: learned `OLD → Shopping`, rename-all to `New`, import `OLD`-described row: category Shopping, merchant `New`; rule list shows value `NEW`; clash merges into the existing rule |
| Just this transaction | unit test: other rows and the alias table untouched |
| Duplicate detection on originals | AT-046 plus a unit test that an edited transaction still counts in `original_row_counts` |
| Delete | AT-049; unit test that other rows survive and a re-import is not a duplicate; integration test for 404 on an unknown id |
| Routes need login and CSRF | integration tests: unauthenticated GET/POST → redirect to `/login`; POST without `csrf_token` → 403, for edit, revert, delete (POST) and alias delete |
| Rename question wording | AT-047 (plural), integration test for the singular form and for no change being saved before the answer |
| Aliases on Categories & Rules | integration test: card lists aliases after a rename-all; alias delete removes only the alias; empty state text |
| Drawer, dialogs, focus | browser test (`@pytest.mark.browser`, `page` fixture): open the drawer from a row, Esc closes it and focus is on that row's edit link; change the merchant, Save, rename dialog appears, Esc closes only the dialog and the drawer remains; no CSP console errors |
| Design match | `factory/validate screens` output for the transaction-edit, transactions and transactions-phone screens, compared with the mockups |
| Everything | `factory/validate all` |

## Risks

- **Existing T009 tests assert that a repayment has no edit page** (`get_editable` returns None; the list hides the pencil). They must be updated to the new behaviour; this is a deliberate consequence of letting the type of a repayment be corrected. `Site.category_options` still skips repayments when it chooses a drawer, so its contract is unchanged.
- **The `rule_offer` and repayment**: a repayment has no category (Other, `categorised_by none`). The form must not offer a rule for it, and the service must ignore a posted category for a saved type of repayment.
- **Merchant rule SQL**: stored rule values are upper case while alias names keep the user's case. Without the `upper(merchant)` comparison a learned rule would never move past transactions after a rename. Covered by a unit test.
- **Dialog inside the drawer**: the native dialog opens through the new app.js hook, not the `#dialog` path; focus and Escape need the browser test. Without JS the page render shows the dialog inline with `open`.
- **`FastAPI` treats empty form values as missing**: hence `details_included`, as `note_included` already does, so a blank amount or merchant is a validation error rather than "keep".
- **Hundredths for zero-decimal currencies**: amounts are entered in major units with up to two decimals for every currency (as stored); JPY shows `¥1,500` for 1500.00. The input echoes the stored value as `1500.00`.
- **Chained and reverse renames** (A to B, then B to C or B back to A) could leave a loop or a dangling alias; handled in `rename_all` and unit tested.
- **Design drift**: the mockup has no date, amount or type fields; they follow the design standard's field style and are checked through the screens run.

## Decisions

Each is also in the decision log.

- Repayments become editable (type changeable both ways) and deletable; T009's repayment exclusion is lifted, because a mis-typed repayment can only be fixed if it can be opened.
- Revert restores date, amount, type and merchant (merchant re-derived from the description, no alias) and clears Edited; category and note are kept, because the originals hold neither.
- Edited is set when a save changes date, amount, type or merchant of that transaction; a rename-all renames the other transactions without marking them Edited, so only the edited row shows the marker and can be reverted.
- `merchant_alias` stores an upper-cased `source_key` and the typed `target_name`, is applied in `imports._classify` before rules, learned merchant rules follow by value rewrite (merge on clash), and merchant-rule SQL compares `upper(merchant)`.
- Validation limits and messages: positive decimal amount of at most 9,999,999.99; date from 2000-01-01 to 366 days after today (Clock); merchant 1 to 255 characters; messages listed in Design; all field errors reported together, nothing saved.
- The rename question is a native dialog in the drawer response (status 200, nothing saved), answered by `rename=all` or `rename=one`; singular wording when only one transaction has the merchant; the edit fields arrive together under `details_included` so older posts still work.
- A type change into repayment sets category Other and drops the rule offer; out of repayment re-runs the categoriser unless the user categorised it by hand. Transaction delete has a confirm dialog; alias delete is a plain POST button. The original values show as an always-visible line, not a hover-only tooltip, for accessibility and so the driver can read it.
- No pack sections: `factory/packs/` is not used by this task.
