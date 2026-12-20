# QA Review — T012: Edit and delete transactions, merchant aliases

Task: T012
Run: RUN-2026-12-21-T012-QA
Base commit: e3294d928774408bcbaedc46196796e357b52ad3

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck, build, test (1296 passed, 32 skipped, all pending for later tasks) and screens (14 passed, 5 skipped) all pass. The five acceptance tests AT-045 to AT-049 are enabled by decorator deletion only (the diff of `tests/acceptance/` shows only removed `@pytest.mark.skip` lines). Only non-blocking issues remain.

## Acceptance Criteria Review

- AT-045 to AT-049 enabled, assertions untouched: met. The diff of `tests/acceptance/test_f08_editing.py` is five removed decorators. The tests pass in the full run.
- Drawer, Edited marker, Revert, rename dialog and delete dialog follow the mockups: met on the evidence available. The screens run passes and the build record states a desktop comparison with `transaction-edit.png`. I did not re-compare the PNGs pixel by pixel, and the phone width of the drawer is covered only by the build record's statement. No clear mismatch is known.
- Editing never writes `original_*`; revert restores date, amount, type and merchant (re-derived from the description) and clears `edited`: met (`revert_edit` in `services/transactions.py`; unit test for the round trip).
- Validation refuses bad input with 400 and a field message: met (domain and integration tests exist and pass).
- Alias behaviour (rename all, upsert, re-point, learned rule follows, alias applied before categorisation on import): met for the specified cases (`services/merchants.py` `rename_all`, `imports._classify`). Edge cases are in Issues 1 and 3.
- Delete any transaction after confirmation; re-import brings it back: met (AT-049, unit tests).
- Repayments editable, type change moves spend: met.
- Categories & Rules aliases card with Delete: met (integration tests pass).
- Unit tests, integration tests, browser test: present and passing (the browser test ran in the build environment; in this run the full `test` pass includes it or skips it per environment).
- `factory/validate all`: reproduced, PASS 5/5.

No `.github/` changes are listed in the build record. I could not run `git diff` on `.github/` because the guard refuses it, so that is unverified; the build record says "No CI changes".

## Correctness Pass Findings

1. SQLite `upper()` is ASCII-only (merchants.py, `count_transactions`, `rename_transactions`, `repoint_aliases`, and the rule recategorise condition) — **confirmed, but narrower than reported, and non-blocking.** I could not run code (QA allows only `factory/validate` and read-only git), so this is established from the code. SQLite's built-in `upper()` leaves non-ASCII letters alone, while `merchant_key` uses Python `str.upper()`.
   - Imported merchants are always upper-cased by Python (`normalise_merchant`), so `CAFÉ NOIR` is stored as `CAFÉ NOIR`. SQLite `upper()` leaves it unchanged and it equals the Python key. The import path works for non-ASCII names.
   - The mismatch appears only for a name the user typed with a lowercase non-ASCII letter, such as `Café Noir`. SQLite gives `CAFé NOIR`, Python gives `CAFÉ NOIR`. A second "rename all" from that name matches zero rows, so the count shows 0 and nothing is renamed. Alias re-pointing and rule moves from such a name are missed in the same way.
   - The claim that the change made rule recategorise worse is **rejected**: before the change the comparison was `merchant == value`, which also fails for a mixed-case name such as `Café Noir`. For imported uppercase names both versions match. The change fixed ASCII mixed-case names such as `Hilltop Deli` and did not break anything that worked.
   - Realism: the PRD and fixtures use fictional ASCII merchants, and I found no non-ASCII merchant in the plan or acceptance data. It is an edge case, so non-blocking (Issue 1).
2. `edited` only ever set True — **spec question, non-blocking.** The recorded decision says `edited` is set when a save changes date, amount, type or merchant, and Revert to original is the way to clear it. Decision logged. Not a reason to send work back.
3. Alias chains with `rename_all` — **confirmed as an edge case, non-blocking.** If alias `B -> X` exists and the user renames `A` to `B` with "all", `A -> B` is stored and a future `A` import becomes `B`, not `X`, because aliases are applied once. The plan's chain handling covers aliases that target the old name and the reverse loop, not a new name that is itself an alias source. It needs the user to type a name that is already an alias source. Non-blocking (Issue 2).

## Issues

1. **Non-blocking, Low:** non-ASCII user-typed merchant names are not matched by `upper(merchant)` in `db/repositories/merchants.py` (and `_recategorise_conditions` in `db/repositories/transactions.py`). Why it does not block: it needs a lowercase non-ASCII letter in a name the user typed, then a second rename or a rule move from that name; no acceptance criterion or normal use covers it. Suggested fix: compare against a Python-computed key (for example, store a normalised key column, or select candidate ids and compare in Python).
2. **Non-blocking, Low:** renaming to a name that is itself an alias source gives inconsistent future imports (`A -> B` while `B -> X`). Why it does not block: it is an unusual chain, outside the acceptance criteria. Suggested fix: resolve the target through the alias map when storing, or apply aliases until stable (with loop protection).
3. **Non-blocking, Low (spec question):** the `Edited` badge stays after restoring the original values by hand. Decided as intended; no action.

### Follow-ups

Candidate follow-up task: "Make merchant matching Unicode-safe and resolve alias chains". It would cover Issues 1 and 2: a Python-computed normalised key for SQL comparison of merchants, alias target resolution, and unit tests with a non-ASCII merchant (`Café Noir`) and a chained rename.

## Test Coverage Review

- Every criterion has a test that fails without the change: the acceptance tests drive the real app through the `Site` driver. The unit tests cover the edit and revert round trip, type changes in and out of spend, alias on a later import, rename followed by a learned-rule lookup, and the validation table. Integration tests cover login and CSRF on every new route, 400 on bad amount or date, and 404 on unknown ids. A browser test covers the drawer and the rename dialog.
- Gap: no test uses a non-ASCII merchant name (Issue 1) or a chained alias onto an existing alias source (Issue 2).
- Shared fakes: I found no new acceptance test that defines its own subclass or stand-in of an internal interface. The acceptance diff contains only decorator removals, so the D-044 rule is met.
- Earlier-increment contract: T009 tests that asserted a repayment has no edit page were changed deliberately (plan Risk 1, recorded decision), and no active acceptance assertion was weakened.
- Checks not run: `git diff` of `.github/` (refused by the guard) and a pixel comparison of the screens against the mockups at phone width.
