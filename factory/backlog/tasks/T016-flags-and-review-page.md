# T016 — Flag uncategorised payments and the Review page
Epic: E6
Milestone: M2
Depends on: T009, T010
Size: M
Priority: 120
Acceptance tests: AT-056

## Summary

After each import, every transaction no rule could categorise is flagged, and a Review page lists the flagged transactions with the reason for each. The count shows in the navigation and on the import-done screen.

Design: `factory/design/screens/review.png`, `review-empty.png`, `review-phone.png`, `import-done.png`

## Scope

In scope:
- **Storage:** Alembic revision for the `flag` table (ADR-004): transaction (ON DELETE CASCADE), reason code, params JSON, created time; one row per transaction and code. `Transaction.reviewed` already exists.
- **Reasons:** `domain/anomalies.py` holds the four reason codes (`uncategorised`, `unusual_amount`, `new_merchant`, `price_change`) and the one function that words a reason from its code and params, in the PRD's words: `Couldn't categorise`, `3× your usual Groceries spend`, `First payment to this merchant, over $150` (amount in the account currency), `Recurring payment increased 12%` (or `decreased`). T018 and T019 only create the flags; the wording is tested here.
- **Flagging on import:** `services/review.py` flags the new batch's transactions inside the same unit of work as `confirm_import` (one commit). Here only `uncategorised`: a purchase or refund with `categorised_by == "none"`, from the first import, with no history needed. Repayments are never flagged (they are not spending). `confirm_import` saves rows with a bulk insert, so read the batch back by `import_batch_id`; no per-row queries.
- **Review page** (`/review`): flagged, unreviewed transactions, newest first, as cards: description, merchant, date, amount, current category, and one reason chip per reason. Empty state `review-empty.png`. Phone layout at 390 px with 44 px touch targets. A transaction deleted or whose import is deleted leaves the list (cascade).
- **Count:** the Review nav item shows the amber badge with the unreviewed count (hidden at 0, `aria-label="Review, 4 to review"`), also in the phone top bar, on every page. Computed with one indexed count query.
- **Import-done:** the flag card (`N transactions flagged` with a Review now button) or `Nothing unusual` (green tick), per the mockup.
- **Driver:** implement `Site.review_items()` (rows with their `reasons`) and `Site.review_count()`; add `data-testid`s `review-card`, `review-reason`, `review-count`.

Out of scope: changing a category, notes, marking reviewed and the dashboard callout (T017); the amount, new-merchant and price-change checks (T018, T019).

## Acceptance Criteria

- [ ] AT-056 is enabled (skip decorator deleted, nothing else changed) and passes.
- [ ] The Review page and the badge match the mockups at desktop and phone width (`factory/validate screens` adds `review`, `review-empty`, `review-phone` and the import-done flag card from the design dataset).
- [ ] Unit tests: reason wording for all four codes (currency-aware amount, whole-number percentage, increased and decreased); flagging skips repayments and categorised rows; an import with 0 flags writes none.
- [ ] Integration tests: `/review` needs login; the badge count matches the list; deleting the import removes its flags; the page is empty after all are reviewed.
- [ ] `factory/validate all` passes.

## Notes

- Keep the flag step a plain function over a batch id so T018 and T019 add their checks to it without touching `confirm_import` again.
- The audit log must stay free of descriptions: log counts only.
