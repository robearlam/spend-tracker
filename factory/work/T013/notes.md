# T013 notes

- Correctness pass: 5 findings. QA rejected 1 (session-close during streaming; FastAPI 0.168.3 keeps it open), confirmed 2 as Low (no Cache-Control, bare HTMX 404), 2 spec questions (tab/CR escape per ADR-004; `?deleted=1` alert). None blocking.
- Unverified: whether the 3 new browser tests ran or were skipped (QA output truncated; Build says they passed).
- Build did not compare the history page to a mockup (none exists).

## Follow-ups
- Add `Cache-Control: no-store` to the CSV export.
- App-wide HTMX 404 handler so stale-tab actions show an error.
- Consider widening formula escaping to leading tab/CR (needs an ADR-004 change).
- Add an HTTP-level export test with more than 500 rows.
