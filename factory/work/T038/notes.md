# T038 notes

## Parked before Plan

`data/upstream/` does not exist. ADR-010 ("Read upstream first") says the first installer
task stops and reports in that case: the scripts are not written from memory, and upstream is
not fetched another way. No planner was dispatched.

Needed in `data/upstream/` (git-ignored), current files from `community-scripts/ProxmoxVE`:

- the contribution guide
- the `ct` and `install` script templates
- `misc/build.func` and `misc/install.func`
- every other function file those two load
- one Python app's `ct` and `install` scripts

## Automatic recovery (D-043), 2026-12-22

Checked again: `data/` holds only `spend-tracker.db`; `data/upstream/` is still absent. These
notes name no alternative, and ADR-010 rules out fetching the files or writing from memory.
No planner was dispatched; parked again.

## Carry-forward once the files are there

- Plan checks every item under ADR-010 "Upstream assumptions" against the copies. Where
  upstream differs, record a decision and amend ADR-010.
