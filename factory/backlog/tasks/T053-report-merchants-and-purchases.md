# T053 — Report top merchants, what changed and biggest purchases
Epic: E18
Milestone: M8
Depends on: T052
Size: L
Priority: 60
Acceptance tests: AT-177, AT-178, AT-179, AT-180, AT-181, AT-182

## Summary

The rest of the reports: Top merchants that open to their transactions, What changed, Biggest purchases and See all transactions, with All time still loading in under 1 second (PRD 006 New Feature 4; ADR-014).

## Scope

In scope: the three reports and the link; the `reporting/_merchant.html` fragment and `open=<rank>`; `reporting` and `reporting-phone` in `tests/screens/test_screens.py`; a performance test (All time, about 20,000 transactions, under 1 second); new limits in `domain/thresholds.py`; `CHANGELOG.md` and README.

Out of scope: export, saved reports, comparing chosen timeframes.

Design: no mockup; follow design standard section 8 and the "Top merchants" card in factory/design/screens/dashboard.png.

## Acceptance Criteria

- Top merchants: up to 10 with positive spend. What changed: up to five risen and five fallen, largest first, `New` when the previous spend is 0 or less; absent (heading too) when there is nothing to compare. Biggest purchases: 10 purchases, by amount then newest.
- Each top merchant is a `<details>` whose summary holds name, spend and count (`4 transactions`, `1 transaction`). Opening it loads its transactions (HTMX, `HX-Target: report-merchant-N`, no `eval`); without JavaScript a link to the same address with `open=<rank>` shows the page with it open. The list is paged. No merchant name is put in an address.
- Page contract: `report-merchant-row` holding `report-merchant-name`, `report-merchant-spend`, `report-merchant-count` and, once open, `report-transaction-row` elements; `report-transaction-row` and `biggest-row` hold `<time datetime>`, `description`, `amount` (`biggest-row` also `category`); `mover-up-row` and `mover-down-row` hold `mover-name`, `mover-before`, `mover-now`, `mover-change`, `mover-new`; the What changed heading reads `What changed`; `see-all-transactions` is the `<a>` to `/transactions` with the same timeframe and category.
- AT-177 to AT-182 are enabled and pass; the performance test passes.
- The screen follows design standard section 8 at desktop and phone width, in light and dark.
