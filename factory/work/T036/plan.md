# Task Plan — T036: Undo puts a whole reviewed group back

Task: T036
Run: RUN-2026-12-22-T036-PLAN
Date: 2026-12-22

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The "Marked reviewed" toast of a group card gets an Undo. Pressing it returns every transaction that save reviewed to the review list, including those flagged only `couldn't categorise` that have since been given a category, and they stay listed through later categorising saves. Categories, notes and rules are not reverted.

## Acceptance Criteria <!-- required -->

PRD acceptance test turned on: **AT-089** (`tests/acceptance/test_f05_review_groups.py::test_f05_undo_puts_the_whole_group_back`; delete the `@pytest.mark.skip` decorator on line 223 only).

1. AT-089 passes; AT-054 to AT-060 and AT-082 to AT-088 pass unedited.
2. A group save that reviews (chosen category that differs, or Mark reviewed) answers over HTMX with a toast holding one Undo form: `action` and `hx-post` `/review/group/undo`, `csrf_token`, and `transaction_ids` = exactly the ids that save acted on, joined with `.`.
3. `POST /review/group/undo` sets `reviewed = false` on those ids in one commit and changes nothing else (category, `categorised_by`, note, rules, flags). Over HTMX it answers 200 with `HX-Redirect: /review`; as a plain post, 303 to `/review`.
4. Undo answers 404 when none of the submitted ids is a reviewed transaction (empty, junk, unknown, or already undone); 303 to `/login` when logged out; 403 without CSRF.
5. After a group Undo, a later categorising save (another card, or the edit drawer) does not remove the group's transactions from the list. This holds for a group saved with or without a category change.
6. A kept flag reads `Couldn't categorise`, with the same chip, icon and `data-code="uncategorised"` as before.
7. The import-done page counts kept flags in neither its bullets nor its flagged total. A transaction that also has another reason is still counted once for that reason.
8. A transaction categorised and reviewed from a single card, and a note-only group save, behave as today (`uncategorised` flags are swept).
9. Deleting a transaction or an import removes its kept flags.
10. The group toast has the same layout, Undo button style and 8 s fade as the single-card toast, at desktop and 390 px; no console or CSP errors when Undo is pressed.
11. `factory/validate all` passes.

## Design <!-- required -->

### UI (`web/templates/review/_group_toast.html`)

Add to the toast, after the `<p>`, the same form as `_reviewed_toast.html` with the same classes:

```html
<form method="post" action="/review/group/undo" hx-post="/review/group/undo" hx-swap="none" class="shrink-0">
  <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
  <input type="hidden" name="transaction_ids" value="{{ transaction_ids | join('.') }}">
  <button type="submit" data-toast-undo class="btn btn-ghost btn-sm h-8 min-h-8 px-2 font-semibold text-ui-accent-text underline max-md:h-11 max-md:min-h-11">Undo</button>
</form>
```

Update the template's header comment (it says a group save has no Undo). Toast text is unchanged. No JS or CSS source change: `app.js` already fades any `[data-toast]` and stops the timer on `[data-toast-undo]`. The mockups `review.png` / `review-phone.png` show this toast style (Undo at the right); the group and single cards themselves do not change.

### HTTP route

`POST /review/group/undo`, form field `transaction_ids: str = ""`, parsed with the existing `_ids`. Declared **before** `/review/{transaction_id}` and `/review/{transaction_id}/undo` (put it straight after `review_group_save`; declared later, `group` is read as a transaction id). Success and 404 as in criteria 3 and 4.

### Data model

No migration. New value `uncategorised_kept` in the existing `flag.code` column.

- `domain/anomalies.py`: module constant `UNCATEGORISED_KEPT = "uncategorised_kept"`. **Not** a `FlagReason` member, because `REASON_ORDER = tuple(FlagReason)` would put it in the import summary.

## Approach <!-- required -->

ADR-009 as written; the existing sweep (`clear_resolved_uncategorised`) matches only `uncategorised` and needs no change.

**`db/repositories/flags.py`**
- New `keep_uncategorised(session, ids: list[int]) -> None`: one `UPDATE flag SET code = UNCATEGORISED_KEPT WHERE code = 'uncategorised' AND transaction_id IN ids`. No commit.
- New `unreview(session, ids: list[int]) -> int`: one `UPDATE "transaction" SET reviewed = false WHERE id IN ids AND reviewed IS TRUE`; returns the rowcount (cast as the other functions here do). No commit.
- `batch_flagged_total`: add `Flag.code != UNCATEGORISED_KEPT`.
- `uncategorised_ids`: the "already flagged" subquery matches both `uncategorised` and `UNCATEGORISED_KEPT`, so a repeated `flag_batch` cannot add a second chip.

**`services/review.py`**
- `update_group`: compute `done = reviewed or changed` before the writes, and when `done` call `queries.keep_uncategorised(session, [row.id for row in found])` **before** `rules.set_user_categories` (which ends with the sweep). After the unknown-category and keyword checks, so a refused save converts nothing.
- `GroupResult` gains `transaction_ids: tuple[int, ...]` = the ids of `found`, read before the commit.
- New `undo_group(session, ids: list[int]) -> None`: `queries.unreview`; rowcount 0 raises `TransactionNotFoundError`; otherwise one commit and `logger.info("Review group undone: %d transactions", n)`.
- `_items`: map `flag.code == UNCATEGORISED_KEPT` to `uncategorised` first, then build both `reason_text(...)` and `Reason(code, ...)` from the mapped code (the template picks the icon and `data-code` from it).
- `batch_flag_summary` needs no edit: `REASON_ORDER` already leaves the kept code out of the bullets.

**`web/routes/review.py`**
- `review_group_save` passes `toast={"summary": result.summary, "transaction_ids": result.transaction_ids}`.
- New `review_group_undo` route. Share the success response with `review_undo` through a small helper (`HX-Redirect` for HTMX, 303 otherwise).

`update_card`, `undo_reviewed`, `services/rules.py` and the test driver are untouched: `Site.review_mark_reviewed_and_undo` in `tests/support/site.py` already exists.

## Slices <!-- required -->

1. Keep the flags: the constant, `keep_uncategorised`, the call in `update_group`, the wording map in `_items`, the two query changes. Unit tests.
2. Undo: `unreview`, `undo_group`, `GroupResult.transaction_ids`, the route. Integration tests.
3. Toast form; update the two existing tests that assert the group toast has no Undo; browser test; enable AT-089; run `factory/validate all` and `screens`.

## Test Plan <!-- required -->

**Unit** (`tests/unit/test_review_groups.py`)
- Group save with a category change, then `clear_resolved_flags`: members carry `uncategorised_kept`; after `undo_group` all are listed, reasons read `Couldn't categorise` with code `uncategorised`, categories, notes and the rule unchanged (5, 6, 3).
- Mark reviewed with no category, `undo_group`, then categorise one member through the transaction edit service: it stays listed (5).
- Note-only group save and a refused save leave the codes `uncategorised` (8). A single-card categorising save still deletes the flag (8).
- `undo_group` with unreviewed or unknown ids raises; with a mix, only the reviewed ones change (3, 4).
- `batch_flag_summary` after a group save: kept-only rows count nowhere; a row with `new_merchant` as well counts once (7).
- `flag_batch` run again after a no-category group save adds no `uncategorised` flag.
- Deleting a transaction, and deleting the import, leaves no kept flag row (9).

**Integration** (`tests/integration/test_review_group_routes.py`)
- The toast's Undo form carries exactly the saved ids, excluding a submitted id already reviewed elsewhere (2).
- Undo success over HTMX (`HX-Redirect`) and plain (303); badge count restored (3).
- Logged out 303 to `/login`; missing CSRF 403 (both HTMX and plain); `""`, junk, unknown, unreviewed and second-press ids 404 (4).
- Update `test_a_success_over_htmx_removes_the_group_and_sends_the_toast_without_undo`: rename, and replace `"<form" not in response.text` with a check of the Undo form.
- Existing statement-count test must still pass (the added update is one statement).

**Browser** (`tests/integration/test_review_browser.py`)
- Update `test_marking_a_group_reviewed_...`: replace the "toast has no buttons" assertion by pressing Undo; the group card returns, badge and "To review" show 3, no console errors (2, 10). Repeat or parametrise at 390 px width, with no horizontal scroll while the toast shows (10). The fade is covered by the existing toast test.

**Acceptance:** AT-089, plus the unedited F5 suites (1).

**Gate:** `factory/validate all` (11); `factory/validate screens` to compare the Review screens with the mockups (10).

## Risks

- Route order: declared after the single-card routes, `/review/group/undo` answers 422. The integration success test catches it.
- An undone group shows `Couldn't categorise` on transactions that now have a category. ADR-009 accepts this.

## Decisions

Decisions made in place of the human, with reasoning. Each is also added to the decision log with factory-state decision add.

1. Flags are kept on every group save that reviews, including Mark reviewed with no category change, not only before applying a category; note-only saves do not convert. Without this, a later categorising save would sweep an undone member, against the task's third criterion.
2. Group Undo acts on whichever submitted ids are still reviewed and answers 404 only when none are, mirroring the group save. The toast carries only the ids the save acted on, so Undo never un-reviews something reviewed elsewhere beforehand.
3. A kept flag counts as already flagged in `uncategorised_ids`, so re-running `flag_batch` cannot show the same reason twice.
