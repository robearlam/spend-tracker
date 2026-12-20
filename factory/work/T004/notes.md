# T004 orchestrator notes

- Plan and Build passed. Build commit 0c5abd2, validate all 5/5.
- Local reference-statement run was not run (sandbox). Unverified; not named anywhere. A person with access should run `uv run python scripts/reader_report.py <path>` before relying on the reader.
- Correctness pass (medium, base ad1fb03..HEAD): 5 findings, all passed to QA.
  QA: #1 amounts.py:83 confirmed, non-blocking; #2 totals.py:28 confirmed, non-blocking; #3 lines.py:49 rejected (follows plan); #4 classify.py:12 rejected (follows plan); #5 extractor.py:28 partly confirmed, low.
- QA verdict: Pass With Minor Issues, no blocking. Review written at qa.md (also review.md, duplicate).
- Advanced to Ship.

## Follow-ups
- "Tighten the statement reader's edge cases": cap trailing whole-number run for zero-decimal currencies; restrict totals fallback to a single label + first amount (must land before T007's totals warning consumes it); run extract_tables only when no text header found. Add tests for the two defects.
