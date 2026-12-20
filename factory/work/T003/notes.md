# T003 notes

- Plan → Build (718b021, validate all 5/5) → QA: Pass With Minor Issues.
- Correctness pass (medium): 5 findings (1 flagged important, 4 nits) passed to QA as carry-forwards; QA found no blocking issues. The important one (no attempt limit on change-password) follows the planner's logged decision that a wrong current password doesn't count toward lockout.
- Not verified by me: I did not re-run `factory/validate all`; I checked that the commit exists and its file list matches the report.
- Build left `factory/decisions.md` uncommitted (it was already modified before Build started).
- QA wrote its review to both review.md and qa.md.

## Follow-ups
- Rate-limit or lockout-count failed current-password checks on /settings/password.
- reset-password: handle Ctrl-C/EOF cleanly.
- change_password: reject or no-op when new == current.
- Settings template: use MIN_PASSWORD_LENGTH instead of hardcoded 12.
- Settings: Export card text vs disabled button, until T013 delivers export.
