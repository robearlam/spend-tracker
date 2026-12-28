# ADR-016: What changed lists regular merchants only

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

## Context

PRD `factory/prds/007-spend-tracker-reporting-fixes.md`: one-off purchases fill Reporting's "What changed" panel. ADR-014 has it cover every merchant of either period and mark `New`. The PRD lists only regular merchants, removes `New`, renames the panel and adds an empty state. No migration, no new dependency, and Reporting stays under 1 second with about 20,000 transactions.

This replaces the "What changed" sentence of ADR-014's "Series and reports". The rest of ADR-014 stands.

## Decision

- **Constants** in `domain/thresholds.py`: `REGULAR_MERCHANT_MONTHS = 3` and `REGULAR_MERCHANT_WINDOW_MONTHS = 12`. They are not `AVERAGE_MONTHS`, which means something else.
- **Window.** A pure function in `domain/periods.py` gives the first and last day, both included, of the 12 whole calendar months ending with the month of the chosen timeframe's last day. It never goes before `date.min` or past `date.max`. The comparison period uses the same window.
- **Who is regular.** A new query in `db/repositories/reports.py` returns the merchant names with a visible (`VISIBLE`, ADR-011) purchase in at least 3 different calendar months of the window, grouped in SQL. Refunds and repayments do not count. It has no category filter. It runs only when there is a comparison. It joins the hidden equivalence test.
- **Filter, then rank.** `services/reporting.py` keeps only regular merchants in both periods' spend before calling `movers`, so the five-per-side limit applies to regular merchants.
- **Hidden or empty.** "Nothing to compare" is judged on all merchants, before the filter: no comparison, or no purchase or refund in the chosen timeframe and no merchant with spend in the previous one. Then `SpendReport.movers` is None and there is no panel. Otherwise the panel shows; with both lists empty it shows `No changes in your regular spending` (test id `mover-none`) and no columns. With one list empty it still says `Nothing rose` or `Nothing fell`.
- **Panel.** The heading is `Changes in regular spending`, followed as before by `from <previous timeframe>`. `Mover.is_new` and the `mover-new` element are removed. Insights' own `New` marker is a different field and stays.

## Consequences

- A merchant under two stored names is judged separately (name derivation is out of scope).
- Purchases later in the end month than a week or custom range still count towards being regular.
- A merchant regular only before the window is not listed, even for a custom range longer than 12 months.
- One more grouped query over at most 12 months on a Reporting load with a comparison.
- Tests of `movers`, the service and the panel change with it.

## Alternatives Considered

- **Filter after taking the top five:** one-offs would still crowd out regular merchants.
- **Count the months in Python:** loads every row of the window.
- **Store a regular flag on the merchant:** a migration, and it depends on the timeframe.
- **Judge "nothing to compare" after the filter:** hides the panel when only one-offs changed, where the PRD wants the empty message.
