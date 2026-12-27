# T054 — Show the merchants behind a category increase
Epic: E19
Milestone: M8
Depends on: T050
Size: M
Priority: 50
Acceptance tests: AT-183, AT-184, AT-185, AT-186

## Summary

An Insights category increase also shows the previous months, the merchants behind it and a link into Reporting (PRD 006 New Feature 5; ADR-014).

## Scope

In scope: the optional `increase` view in `services/insights.py`, its visible-only query (in the hidden equivalence test), `insights/_recommendation.html`, `CHANGELOG.md`.

Out of scope: the rule, title, detail, saving, ranking, dismissal and transaction list; the Dashboard cards and "Above your usual".

Design: factory/design/screens/insights.png (and insights-phone.png); the added content follows design standard section 8.

## Acceptance Criteria

- Up to three previous months inside the data (zero shown for a month with no spend), oldest first, then the selected month. Up to five merchants above their own average over the category's average window, largest increase first; `New` when they had no positive spend in it.
- Page contract, all inside the `recommendation` element after its detail: `insight-month` (month name and amount), `insight-merchant-row` holding `insight-merchant-name`, `insight-merchant-spend`, `insight-merchant-increase`, `insight-merchant-new`; `see-in-reporting` is the `<a>` to `/reporting?month=<month>&category=<id>`.
- The added wording contains neither "recurring", "went up" nor another rule's title text.
- AT-183 to AT-186 are enabled and pass; `test_f07_insights.py` passes unedited.
- The screen matches its mockup's layout, components and states at desktop and phone width, with the added content.
