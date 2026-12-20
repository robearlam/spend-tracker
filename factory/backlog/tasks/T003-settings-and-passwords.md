# T003 — Settings, change password and forgotten password
Epic: E1
Milestone: M1
Depends on: T002
Size: M
Priority: 30
Acceptance tests: AT-013, AT-014, AT-015, AT-017, AT-018

## Summary

The Settings page lets the user change their currency and date format and their password. A forgotten password is reset from the machine running the app with `spend-tracker reset-password`, and the login page explains how.

Design: `factory/design/screens/settings.png`

## Scope

In scope:
- **Settings page** (`/settings`): the version (from package metadata), currency and date format form, Change password form (current, new, confirmation), and Log out. The "Export all transactions as CSV" button is added by T013. Changing the currency only changes display; changing the date format only changes display and future imports. Choosing a currency pre-fills the date format the same way as on the create-account page (reuse the JS from T001) unless the user changed it by hand; `date_format_set_by_user` is stored.
- **Change password**: wrong current password shows `Current password is incorrect` and changes nothing; success keeps the current session and deletes every other session; the new password works and the old one does not.
- **Forgotten password**: a `Forgot your password?` link on the login page to `/login/forgot`, a help page showing `docker compose exec app spend-tracker reset-password` and the command outside Docker.
- **CLI** `spend-tracker reset-password [--username]` in `cli.py`: runs migrations, prompts twice with `getpass.getpass` (not echoed), refuses `Passwords don't match` and `Password must be at least 12 characters` (message on stderr or stdout, non-zero exit, password unchanged), sets the password, clears the login lockout, deletes all sessions, and returns 0. `--username` also prints the username. It reads the data directory from `SPEND_TRACKER_DATA_DIR` like the app.
- **Driver**: implement `Site.change_password`, `Site.settings`, `Site.update_settings`, `Site.link_target`.

Out of scope: CSV export (T013), the version footer's final wording and the release process (M3), budgets.

## Acceptance Criteria

- [ ] AT-013, AT-014, AT-015, AT-017 and AT-018 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The Settings page matches `settings.png` in layout, components and states at desktop and phone width (the `settings` screen moves to DELIVERED; the CSV export card is present but may be inert until T013).
- [ ] Integration tests for every new route: success, unauthenticated redirect, missing CSRF returns 403.
- [ ] The CLI has unit or integration tests for mismatch, too-short, success, `--username`, and clearing a lockout; it never prints the password.
- [ ] `factory/validate all` passes.

## Notes

- AT-016 (reset succeeds, data kept, lockout cleared) is turned on by T006, when transactions can be imported and listed.
- Display of amounts and dates in the chosen format is built in T006; here the settings only store the choice.
