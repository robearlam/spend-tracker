# T032 — Public repository hygiene before the first release
Epic: E10
Milestone: M3
Depends on: T018
Size: S
Priority: 340
Acceptance tests: None

## Summary

No real retailer name remains in tests or docs where the project rules forbid one, and the hygiene script can keep it that way, before the first public release.

## Scope

In scope:
- Replace real retailer or brand names in `tests/integration/test_review_routes.py` (reported near lines 31 and 502, from T017) and anywhere else a search of `tests/`, `scripts/`, `README.md` and `factory/design/` finds them, using the fictional `EXAMPLE ...` merchants. Keep each test's meaning (same words, categories and amounts), and keep assertions that depend on a starter-rule keyword working by using a keyword that is a synthetic test rule or an `EXAMPLE` name the test teaches first.
- `scripts/check_repo_hygiene.py`: add a small committed list of generic non-name checks only if it can be done without naming banks or issuers (for example, flag the `.hygiene-denylist` file being absent in CI as a warning, not a failure). Do not commit a list of real names. Document in `AGENTS.md`-adjacent docs (`RELEASING.md` or the README's contributing note) that the maintainer runs the check with a local `.hygiene-denylist` before each release.
- Verify, and report in the build notes, whether `src/spend_tracker/domain/data/starter_rules.toml` contains real merchant names. Do not change the starter list: whether global and national brands are allowed as keywords is a human ruling (see the M2 retrospective); the file's header already says what is allowed.

Out of scope: rewriting git history; changing starter-rule behaviour.

## Acceptance Criteria

- [ ] A search of `tests/`, `scripts/` and `README.md` for the names the maintainer's local denylist holds (run by the agent only if the file exists) finds nothing; if it does not exist, the build notes list the manual search done.
- [ ] No test changes meaning: the same tests pass with fictional names.
- [ ] `factory/validate lint` and `factory/validate all` pass.

## Notes

- The build notes must not repeat any real name they remove: say "N occurrences in file X".
