# QA Review — T039: Update a Proxmox install with fallback, and document running on Proxmox

Task: T039
Run: RUN-2026-12-22-T039-QA
Commit reviewed: c4c063e
Base: 1d42521ac5f8147fe145a2da1b73410e60ca9338

## Verdict

Pass With Minor Issues

No blocking issue was found.

**The update and rollback have never been executed.** AT-102 to AT-106 are **not run** here (no Docker) and are not counted as passed. Criteria 1 to 5, and the runtime part of 6 and 7, depend on them. They were checked only by reading the script against the upstream copies in `data/upstream/`. CI's `docker` job is their first run, and it is not the required check, so this task can merge while they fail. Read that job's result. The installer is also not confirmed on real Proxmox.

`factory/validate all` was re-run here and passed 5/5 (2412 passed, 16 skipped, 19 screens).

## Acceptance Criteria Review

Criteria are numbered as in the task plan, which covers the task file's five.

| Criterion | Result | Evidence |
|---|---|---|
| 1. On the latest release: says so, exit 0, no restart, no backup | Not run; no defect found by reading | `check_for_release` prints `No update available: spend-tracker (<version>)` and returns 1. The skipped `if` leaves status 0 for `exit`. The stop and the backup are inside the `if`. |
| 2. Newer release: new version, data and settings kept, one backup | Not run; no defect found by reading | Data is outside the replaced folder, and the script never names `/etc/spend-tracker.env` (unit test). The build lines equal the install script's (unit test). |
| 3. One backup after two updates | Not run; no defect found by reading | All four backup names are removed before each copy. |
| 4. Failed download, build or start is rolled back, with the message and a non-zero exit | Not run; no defect found by reading | `update_script` is called plainly by `_cs_run_update`, so `errexit` stays on. A failed `$STD` step reaches `error_handler`, which exits into the restore trap. The restore removes the live side files, copies with `cp -a` (ownership kept), and moves the program back last. The trap passes a non-zero status to `on_exit`. |
| 5. A later good release installs after a rollback | Not run; no defect found by reading | The version file is put back and a `.pending` marker made by the failed run is removed, so the next check compares against the old version. |
| 6. An interrupted update is restored first | Met by reading and a unit test of the order; never executed | It comes before the storage, resource, installation and release checks. |
| 7. Trap armed after the stop, disarmed only on success; build not called in a condition | Met by reading and a unit test of the order; never executed | Lines 121 to 122 and 170 to 171. The build is inline statements. |
| 8. README section and headings | Met | AT-107 and AT-108 pass here. Every content item in the plan is present; no heading starts with "Back up" or "Upgrading" (unit test). |
| 9. Changelog line | Met | Under `Added`. |
| 10. `factory/validate all` passes | Met | Re-run here, 5/5. |

Other checks:

- **Acceptance tests:** the two modules have deleted skip decorators, the unused `PENDING` constants and one unused `import pytest`. No assertion, input or expected text changed.
- **Test driver:** the text it replaces in `app.py` occurs once, the highest migration file number equals the current revision (`0010`), and `upgrade_head` commits before the inserted error. By reading, a fails-to-start release does migrate first.
- **CI:** the diff's file list contains nothing under `.github/`. The `docker` job already runs `pytest -m installer`.
- **Mockups and packs:** the task names no mockup and ran no pack stage.

## Correctness Pass Findings

1. **An interrupted update's restore can overwrite newer data** (`ct/spend-tracker.sh:50`). Confirmed by reading. It is the behaviour ADR-010 step 2 requires, and the plan lists it under Risks, so it is a spec question. One correction to the plan: the crash must fall in a window of about a minute, but the data lost is everything entered until the next `update`, which may be weeks. See issue 1.
2. **The trap is armed only after the stop returns** (`ct/spend-tracker.sh:122`). Confirmed by reading: an interruption or error at line 121 exits through upstream's `on_exit`, which does not start the service. The task, plan and ADR-010 all specify this order, so it is a spec question. See issue 2.
3. **Ctrl-C during a `$STD` step may hide the result message** (`ct/spend-tracker.sh:80`). Plausible, not confirmed: `silent()` redirects a function call, and whether bash undoes that before the EXIT trap could not be run here. The restore itself is unaffected. See issue 3.
4. **`update` exits 0 when the release check fails** (`ct/spend-tracker.sh:175`). Confirmed. The helper returns 1 for "no update", and 6, 7, 22, 73 or 250 for errors; all of them end in exit 0. See issue 4.
5. **A signal between lines 170 and 171 gives a false message** (`ct/spend-tracker.sh:170`). Confirmed by reading: with `.previous` already renamed, the restore only restarts the new version but reports the old one as restored. See issue 5.

## Issues

1. **Medium, non-blocking (spec question). After a power loss or kill late in an update, the new version can run on reboot, and the next `update` replaces its database with the older backup.** Doesn't block: it needs a crash in a short window, not normal use, and ADR-010 requires the restore. Resolved in the decision log. Suggested: before line 50, set the live database files aside under another name and print where they are. AT-102 and AT-104 count database files in the data folder, so this must happen only on the interrupted path.
2. **Low, non-blocking (spec question). Ctrl-C, SIGTERM or an error while the service is stopping leaves the app stopped, with no message about it.** Doesn't block: nothing has been changed yet, so no data is at risk, and starting the service or rebooting recovers it. Resolved in the decision log. Arming the trap before the stop is safe, because `_st_restore` only restarts the service when `.previous` is absent. The unit test and ADR-010's wording would change with it.
3. **Low, non-blocking. The result message may go only to the log after Ctrl-C during a build step.** Doesn't block: the old version is still restored, the exit is still non-zero, and ordinary build failures are not affected.
4. **Low, non-blocking. A failed release check exits 0.** Doesn't block: nothing is changed, no criterion covers it, and upstream's reference script `ct/babybuddy.sh` does the same. The helper prints an error in most cases, but by reading a 404 (for example, while the repository is private) returns without one.
5. **Low, non-blocking. A signal between the rename and the disarm reports the wrong running version.** Doesn't block: the gap is two adjacent commands, and the new version has already passed its health check.

## Test Coverage Review

- **Criteria 8 to 10** have tests or checks that pass here; the README tests would fail without the change. The changelog line has no test and needs none.
- **Criteria 6 and 7** have unit tests of the order of the script's text. They would fail if the steps were moved or removed, but they do not show that a restore works. No container test starts with a leftover `.previous` folder, so criterion 6 stays unexecuted even in CI.
- **Criteria 1 to 5** rest on AT-102 to AT-106, which have never run. They also load upstream's live functions and need the network.
- **Failed download** has a driver fault but no update test. By reading, it takes the same restore path as a failed build.
- **Stand-ins (D-044):** no test defines one for an internal interface. The `df` and `curl` shims replace system commands inside the test container.

## Follow-ups

Candidate follow-up task: **harden the Proxmox update's interruption handling** (issues 1 to 5), with container tests for an update that finds a leftover `.previous` folder and for a failed download.

For the maintainer:

- Check the CI `docker` job on the pull request before relying on `update`: it is the first run of AT-102 to AT-106.
- Try an install and an update on a real Proxmox server; neither is confirmed there.
