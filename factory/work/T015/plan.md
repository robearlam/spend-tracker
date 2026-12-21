# Task Plan — T015: Correct rule, merchant and search matching

Task: T015
Run: RUN-2026-12-21-T015-PLAN
Date: 2026-12-21

## Goal

Re-categorising past transactions, renaming merchants and searching behave the same way for every
kind of text, including non-ASCII names, and the rule screens report bad input cleanly. This clears
the M1 follow-ups (T006, T009, T011, T012) that T017 builds on: teaching a merchant re-uses
`recategorise_matching`, so it has to follow the categoriser first.

## Acceptance Criteria

1. **Re-categorisation follows the categoriser.** `rules.recategorise_matching` moves a candidate row
   only when the rule being applied is the rule that `Categoriser.assign` picks for that row
   (learned beats starter, longest keyword wins, merchant beats keyword on a tie). A row that a
   longer learned keyword still owns stays where it is and is not counted. The existing guards stay:
   not the excluded id, not a repayment, not `categorised_by == "user"`, and a reviewed row moves
   only from Other.
2. **Preview equals move.** `preview_rule_edit(...).past_matches` is the number `save_rule_edit(...,
   recategorise=True)` moves, for the same data (including a rule that loses rows to a longer
   keyword). Both come from one code path.
3. **Same result from every caller.** The T009 route (edit transaction drawer), T011 (edit rule)
   and T012 (rename flow) all reach the same function.
4. **Unicode-safe merchant matching.** Merchant comparison in SQL uses the same key function as the
   Python matcher (`normalise_text`), not SQLite `upper()`/`lower()`. A merchant such as
   `CAFÉ ÉTOILE` (or `Café Étoile`) renamed twice with "all transactions" renames every row both
   times. `count_for_merchant` counts it correctly.
5. **Alias chains.** After A renamed to B, then B renamed to C (both "all"), past transactions of
   A and B show C, and a future import of A resolves to C. `apply_alias` also follows a chain
   already stored (A to B, B to C) to the end, and stops on a cycle.
6. **Search folds non-ASCII case.** Searching `café` finds a description or merchant `CAFÉ ...`, and
   searching `CAFÉ` finds `café`. `%` and `_` in the search still match themselves. The 20,000-row
   dashboard performance test still passes.
7. **Keyword length.** The keyword inputs (rule edit form, rule offer in the transaction drawer)
   carry `maxlength="255"`. The service refuses a longer keyword with `Keyword must be 255
   characters or fewer` (rule edit and learning a rule) and changes nothing. It no longer truncates
   silently.
8. **Rejected category stays selected.** When the transaction drawer or the rule edit form is
   re-rendered after `Choose a category`, the form shows the submitted choice, not the saved one
   (an id that no longer exists shows an empty "Choose a category" option selected).
9. **`next` is same-site only.** Both `safe_next` helpers accept a path only when it is the
   section path itself or the path followed by `/` or `?` (`/categories`, `/categories?q=x`,
   `/categories/rules/3/edit`; `/transactions`, `/transactions?month=2026-11`). Refused, falling
   back to the section path: `//host`, `https://host`, `\\host`, `/categoriesfoo`,
   `/transactionsfoo`, values with control characters or a backslash, and a `..` path segment.
10. **Category edit.** `POST /categories/{id}/edit` with a non-empty, non-numeric `colour_index`
    returns 400 with `Choose a colour` and the form re-rendered; an empty or absent value still keeps
    the current colour.
11. **Starter toggle.** `POST /categories/rules/starter/{key}/enabled` accepts only `enabled=true`
    or `enabled=false`; a missing or other value returns 400 and changes nothing.
12. **Rule form.** The HTMX form in `_rule_form.html` disables its submit buttons while the request
    runs (`hx-disabled-elt`).
13. **Other-protected over HTMX.** An `OtherProtectedError` on an HTMX request returns a small error
    fragment (status 400) instead of the full Categories page; a plain request still gets the full
    page with the message.
14. No acceptance test file is edited; the M1 acceptance tests still pass; `factory/validate all`
    passes.

PRD acceptance tests turned on: none (the task lists "None").

## Design

### UI

No new screens. Changes inside existing markup, using the existing macros and tokens.

- `categories/_rule_form.html`: keyword input gets `maxlength="255"`; the HTMX form gets
  `hx-disabled-elt="find button[type=submit]"` (the same value `categories/_edit_form.html` and
  `transactions/_edit_form.html` use; `this` on a form disables nothing, so the buttons are
  targeted instead).
- `transactions/_edit_form.html`: `rule_keyword` input gets `maxlength="255"`.
- New `categories/_error.html`: the existing `error_alert(message)` macro in a small wrapper, used
  as the HTMX body for an Other-protected error. It swaps into whatever target the request had
  (`#drawer` or `#dialog`), like the other 400 fragments of these forms.
- `macros/category_select.html`: when `selected` matches no choice, render a leading
  `<option value="" selected disabled>Choose a category</option>` and no colour dot class; the dot
  uses `cat-dot` with no colour index. Behaviour with a valid selection is unchanged.

### HTTP routes and forms

| Route | Change |
|---|---|
| `POST /categories/{id}/edit` | non-numeric `colour_index` gives 400 `Choose a colour` (re-render, `InvalidColourError`) |
| `POST /categories/rules/starter/{key}/enabled` | `enabled` must be `true` or `false`, else 400 (`HTTPException(400)`; only a crafted request reaches it) |
| `POST /categories/rules/{id}/edit` | over-long keyword gives 400 with the message; rejected category stays selected |
| `POST /transactions/{id}/edit` | rejected category stays selected; over-long `rule_keyword` gives 400 with the message |
| every `next` redirect | goes through one shared validator (below) |
| Other-protected on HTMX (`move`, `edit_page`, `edit_save`, `delete_page`, `delete_save` in `routes/categories.py`) | 400 + `categories/_error.html` fragment |

Shared helper `web/redirects.py`:

```python
def same_site_path(value: str | None, section: str) -> str
```

Returns `value` when it is `section`, or starts with `section + "/"` or `section + "?"`, is
printable, has no backslash, does not start with `//`, and `urlsplit(value)` has no scheme or
netloc and no `..` path segment; otherwise returns `section`. `categories.safe_next` and
`transactions._safe_next` become one-line wrappers (`PAGE_PATH`, `LIST_PATH`).

### Data model

No schema change and no Alembic revision. Stored keys (`learned_rule.value`,
`merchant_alias.source_key`) are already `normalise_text` output; the change is that SQL now
computes the same function instead of SQLite `upper()`. A folded stored column was rejected (see
Decisions).

New SQL function, registered on every connection in `db/engine.py::_set_pragmas`:

```python
dbapi_connection.create_function("st_key", 1, _sql_key, deterministic=True)
# _sql_key(value: str | None) -> str: "" for None, else normalise_text(value)
```

`db` may import `domain` (layer rule), so `engine.py` imports `normalise_text`. Repositories call it
as `func.st_key(column)`.

### Domain and service surface

- `domain/thresholds.py`: `RULE_VALUE_MAX_LENGTH = 255` (PRD: none; the column is `String(255)`),
  replacing `MAX_RULE_VALUE_LENGTH` in `services/rules.py`.
- `domain/errors.py`: `RuleValueTooLongError` with message `Keyword must be 255 characters or fewer`
  (built from the threshold).
- `domain/merchant.py::apply_alias(merchant, aliases)`: follows the chain
  (`key -> name -> key(name) -> ...`) with a visited set, so a cycle stops at the first repeat.
- `services/rules.py`:
  - `Assignment` gains `rule_ref: str = ""` (`"learned:<id>"`, `"starter:<key>"`, empty for none).
    `Categoriser.assign` fills it from `RuleMatch.rule_ref`.
  - `Categoriser.with_rule(spec: LearnedRuleSpec) -> Categoriser`: a copy where the learned spec
    with the same id is replaced, or the spec is appended.
  - `check_keyword_length(keyword: str) -> None`, raising `RuleValueTooLongError` when
    `len(normalise_text(keyword)) > RULE_VALUE_MAX_LENGTH`. Called from `learn_rule`, `_edited`, and
    at the top of `services/transactions.save_edit` when `remember_rule` is on (before any change).
  - `_winning_ids(session, kind, value, category_id, exclude_id) -> list[int]`: builds the spec (the
    saved rule's id if `rule_store.find(kind, value)` finds one, else one more than the highest
    learned id), gets candidates from the repository, runs `load_categoriser(session).with_rule(spec)
    .assign(...)` over each and keeps the ids whose `rule_ref == f"learned:{spec.id}"`.
  - `recategorise_matching` (same signature) updates those ids in chunks of 500.
  - `preview_rule_edit` counts `len(_winning_ids(...))` using the edited rule's own id, so the
    unsaved kind, value and category are what is tested.
- `db/repositories/transactions.py`:
  - remove `_like_pattern` and `ilike`; search becomes
    `func.instr(func.st_key(col), normalise_text(term)) > 0` over `original_description` and
    `merchant` (OR);
  - `recategorise_candidates(session, *, kind, value, other_id, exclude_id) ->
    list[tuple[int, str, str, str]]` (`id, original_description, merchant, type`) using the existing
    guard conditions plus `st_key(merchant) == normalise_text(value)` (merchant kind) or
    `instr(st_key(original_description), normalise_text(value)) > 0` (keyword kind). It replaces
    `_recategorise_conditions`, `recategorise` and `count_recategorisable`;
  - `set_categories(session, ids, category_id)`: the chunked update, `categorised_by = "learned"`.
- `db/repositories/merchants.py`: `repoint_aliases`, `count_transactions`, `rename_transactions`
  compare `func.st_key(col) == key` instead of `func.upper(col)`.

## Approach

One key function. `normalise_text` (upper-case, single-spaced) is already how the Python matcher,
the stored rule values and the alias keys are made. The bugs come from SQL using a different
function (`upper()`/`lower()` and `ILIKE` are ASCII-only in SQLite). Registering `normalise_text` as
a deterministic SQLite function (`st_key`) makes the database use the very same function, so there
is nothing to backfill and the two sides cannot drift. The cost is a Python call per row on a scan
the queries already did (a leading-wildcard `LIKE` and `upper(col)` already defeated the indexes);
at about 20,000 rows that is a few tens of milliseconds, and the dashboard path does not use it.

Re-categorisation reuses the categoriser instead of re-implementing precedence in SQL. SQL narrows
to candidates with the existing guards plus the rule's own match; Python then asks
`Categoriser.assign` which rule wins and keeps only rows the rule owns. The preview and the move
share `_winning_ids`, so the number shown cannot differ from the number moved. The categoriser is
loaded once per call, as for an import. Rules that are not yet saved (an edited rule previewed, or
`recategorise_matching` called with a kind and value that have no row, as the existing unit tests
do) are handled by substituting or appending a spec.

Alias chains are fixed at both ends: `repoint_aliases` (now non-ASCII safe) re-targets A to C when B
is renamed to C, and `apply_alias` follows any chain that is already stored.

The route edges are small and independent. A single `same_site_path` replaces two copies of a loose
prefix check. The HTMX Other-protected response is one helper in `routes/categories.py`
(`other_protected(request, session, error)`) used at the five call sites.

Files touched: `db/engine.py`, `db/repositories/{transactions,merchants}.py`,
`domain/{thresholds,errors,merchant}.py`, `services/{rules,transactions}.py`,
`web/redirects.py` (new), `web/routes/{categories,rules,transactions}.py`,
`web/templates/categories/{_rule_form,_error}.html`, `web/templates/transactions/_edit_form.html`,
`web/templates/macros/category_select.html`.

## Slices

1. **Domain.** `RULE_VALUE_MAX_LENGTH`, `RuleValueTooLongError`, chain-following `apply_alias`.
   Unit tests in `tests/unit/test_merchant.py`.
2. **SQL key function.** Register `st_key` in `db/engine.py`; switch the three
   `db/repositories/merchants.py` queries and the search condition in `db/repositories/transactions.py`.
   Unit tests: non-ASCII search and double rename-all (`test_transactions_service.py`,
   `test_transaction_details_service.py` or a new `test_merchants_service.py`).
3. **Categoriser-led re-categorisation.** `Assignment.rule_ref`, `Categoriser.with_rule`,
   `recategorise_candidates`, `set_categories`, `_winning_ids`; rewire `recategorise_matching` and
   `preview_rule_edit`; delete the replaced repository functions. Existing re-categorise tests stay
   green unchanged; add the new ones (see Test Plan).
4. **Keyword length.** `check_keyword_length` in `learn_rule`, `_edited` and `save_edit`; `maxlength`
   on both inputs. Tests.
5. **Redirects.** `web/redirects.py`; both `safe_next` helpers use it. Tests.
6. **Rule and category route edges.** `colour_index`, starter `enabled`, `hx-disabled-elt`, the
   Other-protected fragment, rejected category stays selected (both forms, plus the select macro
   placeholder). Tests.
7. **Gate.** `factory/validate all`; confirm no file under `tests/acceptance/` changed.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `tests/unit/test_rules_service.py`: a keyword rule `EXAMPLE` loses to an existing longer learned keyword `EXAMPLE BAKERY`: the longer rule's rows stay, `moved` excludes them; a starter keyword that is longer does not beat a learned rule; the new longer rule does take rows from a shorter one; a merchant rule ties with a keyword rule of equal length and wins. Existing guard tests (user, reviewed, repayment, exclude, `%` literal) pass unchanged. |
| 2 | `test_rules_service.py`: with a rule that loses some rows, `preview_rule_edit(...).past_matches == save_rule_edit(..., recategorise=True)` return value. |
| 3 | `test_transaction_edit_service.py`: the `save_edit` learned-rule path leaves a longer-keyword row alone; `test_rules_service.py` covers `save_rule_edit`. |
| 4 | Unit test with a `Café Étoile` merchant (three rows, mixed case): `rename_all` to `Café Noir`, then `rename_all` back/on to `Café Doré`; every row renamed each time; `count_for_merchant` returns 3. |
| 5 | Unit test: A to B then B to C with `rename_all`; transactions show C; `load_alias_map` gives A to C and B to C; `apply_alias("A", map)` is C. `test_merchant.py`: hand-built chain A to B to C resolves to C; cycle A to B to A terminates. |
| 6 | `test_transactions_service.py`: `list_transactions(search="café")` finds `CAFÉ ÉTOILE` and `search="CAFÉ"` finds `café ...`; `50%` still literal. `test_dashboard_performance.py` untouched and passing. |
| 7 | Unit: `learn_rule` and `save_rule_edit` with a 256-character keyword raise `RuleValueTooLongError`, nothing saved; 255 accepted. Integration (`test_categories_routes.py`, `test_transaction_edit_routes.py`): `maxlength="255"` present in both forms; over-long post gives 400 with the message and the saved rule/category unchanged. |
| 8 | Integration: `POST /transactions/{id}/edit` with an unknown `category_id` re-renders with `Choose a category` selected; `POST /categories/rules/{id}/edit` with another valid category plus an empty keyword re-renders with that category `selected`. |
| 9 | `tests/unit/test_redirects.py` (table-driven): refused `//host`, `https://host`, `\\host`, `/categoriesfoo`, `/transactionsfoo`, `/categories/../x`, a value with a newline; accepted `/categories`, `/categories?q=a&page=2`, `/categories/rules/3/edit`, `/transactions?month=2026-11`. Integration: a POST with `next=//host` redirects to the section path. |
| 10 | Integration (`test_categories_manage_routes.py`): `colour_index=abc` gives 400 `Choose a colour`; empty keeps the colour. |
| 11 | Integration (`test_categories_routes.py`): no `enabled`, `enabled=maybe` give 400 and leave the rule on; `true` and `false` still work. |
| 12 | Integration: the rule edit drawer fragment (HX-Request) contains `hx-disabled-elt`. |
| 13 | Integration: HTMX (`HX-Request: true`) `POST /categories/{other_id}/edit` returns 400 with `Other is used for transactions that don't match a rule` and no page shell (`Categories & Rules` heading absent); the same without HX-Request returns the full page. |
| 14 | `factory/validate all`; `git diff --stat -- tests/acceptance` is empty. |

## Risks

- **Per-row Python function in SQLite.** Search and rename scan every row calling `st_key`. Mitigated
  by single-user data sizes (the PRD's 20,000 rows is a few tens of ms); add a search timing check
  inside the existing performance test only if it is cheap, otherwise leave it.
- **`create_function(deterministic=True)`** needs SQLite 3.8.3 or later; the bundled Python 3.12
  library is far newer. Migrations use their own engine and never call `st_key`.
- **A pending preview and the move must agree.** `preview_rule_edit` simulates the edited rule; a
  bug in `with_rule` would break the "Yes moves N" promise, hence criterion 2's test.
- **Existing tests call `recategorise_matching` with no saved rule.** Handled by the sentinel id
  (highest learned id plus one); keep those tests unchanged as the regression check.
- **`saved edit` then error.** `save_edit` now raises on a long keyword before changing anything;
  other errors raised later already leave the session uncommitted, which the route relies on.
- **Upper-casing is not full Unicode case folding** (for example NFC vs NFD input, Turkish dotless
  i). Out of scope; the key stays `normalise_text` so stored values remain valid.

## Decisions

1. Use `normalise_text` registered as a SQLite function (`st_key`) as the single key, rather than a
   stored folded column or a `casefold()` key: no migration or backfill, no write path can leave a
   column stale (imports, edits, bulk renames), and stored rule and alias keys stay valid. The
   task's "stored column or Python-side fold" allows either.
2. Candidates are narrowed in SQL then ranked by `Categoriser.assign`; the preview uses the same
   path, because a second implementation of precedence would let the shown count drift from the move.
3. An unsaved rule gets a sentinel id (highest learned id plus one) so existing direct callers and
   tests still work.
4. A keyword over 255 characters is refused with `Keyword must be 255 characters or fewer` (the PRD
   has no wording; modelled on `Category name must be 1 to 40 characters`) rather than truncated;
   a merchant name is still cut to the column width because it comes from a statement, not typing.
5. `safe_next` becomes one shared validator requiring the section path followed by end, `/` or `?`,
   as the T009 and T011 follow-ups ask; `..` segments are refused too.
6. `hx-disabled-elt="find button[type=submit]"` instead of the task's literal `this`: the attribute
   sits on the form, and disabling a form disables nothing; this matches the two existing drawer forms.
7. A non-numeric `colour_index` on category edit uses the existing `Choose a colour` message; an
   empty value keeps the colour (the no-JavaScript path).
8. The starter toggle rejects an invalid `enabled` with a bare 400: only a crafted or stale request
   gets there, so there is no PRD wording to show.
9. A rejected (non-existent) category shows an empty disabled "Choose a category" option rather than
   a made-up selection, since a deleted category cannot be selected.
10. The Other-protected HTMX fragment is returned with status 400 and swaps into the request's own
    target, the same as other 400 form fragments in these drawers.
