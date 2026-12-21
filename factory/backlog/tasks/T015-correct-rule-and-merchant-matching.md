# T015 — Correct rule, merchant and search matching
Epic: E8
Milestone: M2
Depends on: T009, T011, T012
Size: M
Priority: 110
Acceptance tests: None

## Summary

Re-categorising past transactions, renaming merchants and searching all behave the same way for every kind of text, and the rule screens report bad input cleanly. This clears the M1 follow-ups that Feature 5 builds on: teaching a merchant (T017) re-uses `recategorise_matching` to clear review flags, so it has to be right first.

## Scope

In scope:
- **Re-categorisation follows the categoriser** (T009 follow-up): `recategorise_matching` runs each candidate through `Categoriser.assign` and moves only the rows where the new rule is the one that wins (learned beats starter, longest keyword wins). A row that another, stronger rule still owns stays where it is. Same result whether called from T009, T011 or T012.
- **Unicode-safe matching** (T012 follow-up): merchant matching for "rename and future ones" and for learned merchant rules folds case with `casefold()` / the same key function everywhere (no SQLite `lower()` on non-ASCII). A non-ASCII merchant renamed twice with "all transactions" renames every row. Alias chains (A renamed to B, later B renamed to C) resolve to C for past and future imports.
- **Search folds non-ASCII case** (T006 follow-up): searching transactions for `café` finds `CAFÉ`. Do it with a stored folded column or a Python-side fold, not `LIKE` on raw text; keep the dashboard-size performance test passing.
- **Rule form edges** (T009 and T011 follow-ups): the keyword input has `maxlength=255` and the service refuses a longer one with the PRD-style message; a rejected category stays selected when the form re-renders; `_safe_next` accepts only same-site relative paths; `edit_save` rejects a non-numeric `colour_index`; the starter toggle rejects a missing or invalid `enabled`; `_rule_form.html` gets `hx-disabled-elt="this"`; an Other-protected error on an HTMX request returns a small error fragment, not a full page.

Out of scope: any new rule kind, changes to the starter rules, and the stale-tab HTMX handler (T017).

## Acceptance Criteria

- [ ] Unit tests: a learned rule that loses to a longer keyword leaves those rows alone; a non-ASCII merchant (for example `CAFÉ ÉTOILE`) is renamed in full on a second rename-all; alias chain A to B to C shows C; search finds a non-ASCII description in either case.
- [ ] Integration tests for each rule-form edge above, including the HTMX error fragment and `_safe_next` refusing `//host`, `https://host` and `\\host`.
- [ ] No acceptance test changes; the M1 acceptance tests still pass.
- [ ] `factory/validate all` passes.

## Notes

- Finding references: T012 notes findings 1 and 3; T009 notes follow-up; T011 notes follow-up; T006 notes follow-up.
- Anything that changes a stored key (a folded search column) needs an Alembic revision that backfills it.
