# QA Review — T036: Undo puts a whole reviewed group back

Task: T036
Run: RUN-2026-12-22-T036-QA
Commit reviewed: 1e52287
Base: 346b126604055d7c2639d1e5f89a990d266114b7

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was re-run here and passed (5/5: 2354 passed, 3 skipped, 19 screens). The skips are the three Docker tests, which need `SPEND_TRACKER_DOCKER_TESTS=1`. No T036 criterion depends on them.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-089 enabled and passing; AT-054 to AT-060 and AT-082 to AT-088 pass unedited | Met | The acceptance diff removes the AT-089 skip decorator and the `import pytest` it left unused (recorded by Build). No assertion changed. `acceptance.toml` marks AT-089 enabled. All pass. |
| Screen matches the mockups at desktop and phone width; group toast looks and fades like the single-card toast | Met | Built `review.png` and `review-phone.png` were read beside the mockups; this task changes no card. No built screenshot shows a toast, so the toast was compared in the templates: `_group_toast.html` uses the same classes, `data-toast`, `data-toast-undo` and Undo button as `_reviewed_toast.html`, and `app.js` handles both the same way. The browser test presses Undo at 1280 px and 390 px and checks there is no horizontal scroll. |
| After a group Undo, a later categorising save does not remove the group's transactions | Met | `keep_uncategorised` runs before `set_user_categories` and its sweep. AT-089 covers a save on another card; `test_an_undone_group_stays_listed_through_a_later_edit` covers the edit drawer. |
| A single-card categorised and reviewed transaction still has its flag cleared | Met | `update_card` is unchanged. `test_a_single_card_categorising_save_still_sweeps_the_flag`. |
| Deleting removes kept flags; import-done does not count them | Met | `batch_flagged_total` excludes the kept code and `REASON_ORDER` leaves it out of the bullets. Unit tests cover both deletes and the summary. See issue 1. |
| Integration tests for the undo route; a browser test presses Undo with no CSP console errors | Met | Success (HTMX and plain), logged out, missing CSRF 403, empty, junk, unknown, unreviewed and second-press 404. Browser test asserts no recorded problems. |
| `factory/validate all` passes | Met | Re-run here. |

Plan and ADR-009: the code follows both. The route is declared before `/review/{transaction_id}`, takes `transaction_ids` joined with `.`, commits once and changes only `reviewed`. The toast carries only the ids the save acted on. A kept flag is mapped to `uncategorised` before its wording and `data-code` are built. There is no migration. Layer rules, CSRF, CSP and logging (counts only) hold. No workflow file changed and the project has no packs.

## Correctness Pass Findings

1. **Mark reviewed with no category also keeps the flags of still-uncategorised rows** (`services/review.py:594`). Confirmed by reading: the behaviour is as described, but it is what was decided. It is a spec question, not a defect; see issue 1. The suggested fix (convert only rows that end with a category) is rejected: a row left unconverted would be swept by a later categorising save after Undo, which breaks the third criterion.
2. **Undo returns to page 1** (`web/routes/review.py:304`). Confirmed by reading. It is what the task scope asks for ("as the single-card Undo does"), so it is a spec question; see issue 2.

## Issues

1. **Low, non-blocking (spec question).** After a group Mark reviewed with no category change, the import-done page stops counting rows that are still uncategorised, while rows reviewed from a single card are still counted. After an Undo, giving such a row a category (edit drawer, or a rule that moves it) leaves it listed as `Couldn't categorise` until it is reviewed again. PRD Feature 4 would clear that flag. Doesn't block: ADR-009 converts on every reviewing group save and leaves kept flags out of the import summary, and the task's third and fifth criteria require both results. Resolution recorded in the decision log.
2. **Low, non-blocking (spec question).** A group Undo from page 2 or later lands on page 1, so the restored cards may be out of view and input typed on other cards is lost. Doesn't block: the task scope specifies this, it matches the single-card Undo, and the group is back in the list as PRD 002 requires. Resolution recorded in the decision log.

## Test Coverage Review

Each criterion has a test that would fail without the change: AT-089, the new unit tests in `tests/unit/test_review_groups.py` (kept codes, later edit, note-only and refused saves, mixed Undo ids, import summary, repeated `flag_batch`, both deletes), the route tests in `tests/integration/test_review_group_routes.py` and the browser test. No new test defines a stand-in for an internal interface (D-044). The two existing tests that asserted the group toast had no Undo were updated to the new behaviour; neither is an acceptance test.

Not covered: the import-done count for a still-uncategorised row kept by a no-category save is not asserted as such (the summary test exercises the same query). The 8 s fade is covered only by the existing toast test.

## Follow-ups

One candidate follow-up task, "Review Undo polish": keep the current page on both Undo routes (issue 2), and decide whether import-done should count kept rows that are still uncategorised (issue 1, which needs a change to ADR-009 and the fifth criterion).
