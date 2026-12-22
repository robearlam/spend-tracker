# QA Review — T038: Install Spend Tracker in a Proxmox LXC container with one command

Task: T038
Run: RUN-2026-12-22-T038-QA-REV3-2
Commit reviewed: fb4757e
Base: d3650dd8fb75eec6a2869f6f2ddb32bb2393bc08

## Verdict

Pass With Minor Issues

No blocking issue was found. The earlier blocking issue (login banner in the test driver's command output) is fixed by reading: `Machine.sh` now runs `bash -c`, and nothing else in the driver opens a login shell.

**The container tests have never run.** AT-096 to AT-100 and `test_f11_proxmox_service.py` are **not run** here (no Docker), and they are not counted as passed. Criteria 1 to 5 and the runtime part of 8 depend on them, as does the task's own wording that AT-096 to AT-100 "pass in CI". CI's `docker` job is their first run. It is not the required check (ADR-010), so this task can merge while they fail. Read that job's result.

`factory/validate all` was re-run here and passed 5/5 (2404 passed, 18 skipped, 19 screens). The host half on real Proxmox cannot be tested by the factory.

## Acceptance Criteria Review

Criteria are numbered as in the task plan, which covers the task file's six.

| Criterion | Result | Evidence |
|---|---|---|
| 1. AT-096: service active, enabled, not root, `/setup` on 7736 | Not run; no defect found by reading | Unit file has `User=spend-tracker`, port 7736, and is enabled with `--now`. The test's output comparisons are no longer polluted by the banner. |
| 2. AT-097: version shown, data apart, no Docker | Not run; no defect found by reading | The version is read from `~/.spend-tracker`; data is in `/var/lib/spend-tracker`, program in `/opt/spend-tracker`. |
| 3. AT-098: data after a restart | Not run; no defect found by reading | `wait_until_booted` now sees only the `systemctl` output. |
| 4. AT-099: `reset-password` as root | Not run; no defect found by reading | The wrapper `exec`s `runuser -u spend-tracker --`, so standard input and the exit code pass through. |
| 5. AT-100: failed download gives no URL and no service | Not run; no defect found by reading | `:7736` appears in the install script only in `ExecStart`, which the failure never reaches. |
| 6. AT-101: one marked override block | Met | Passes here. |
| 7. Container defaults, no extra questions | Met by reading and unit tests; not confirmed on Proxmox | Every `var_*` default is tested. `NSAPP` and `var_install` are set after `variables`. |
| 8. Restarts after a kill; settings file mode, written once; `/usr/bin/update` pulls from this repository | Met by reading; container test not run | `Restart=always`; 0640 `root:spend-tracker` guarded by `! -f`. `write_update_entrypoint` writes the two exports in the exact quoted form the test expects, from the `app` value. |
| 9. `shellcheck` in `lint`; disables give codes and reasons | Met | `lint` passes and runs it on both scripts. A unit test checks the disables. |
| 10. Both statements in the task record; container tests reported as not run; `validate all` passes | Met | `build.md`, Summary and "Acceptance Tests Enabled". |
| 11. ADR-010 amendment, including the templates point | Met | The amendment matches the plan's text; assumptions are marked checked, with 1 and 4 noted as different. |

Other checks:

- **Since the last round:** `git diff f3739f5..HEAD` is one line of the driver plus a comment. No assertion or shipped script changed.
- **Acceptance tests:** `test_f11_proxmox_install.py` has six deleted skip decorators and no other change.
- **CI:** the guard refused `git diff` on `.github/`, so `ci.yml` was read as it stands. It has one added installer step in the `docker` job and its comment, matching the diff's line counts. Job names, triggers and the existing steps are intact, and no secrets are used.
- **Network check in a container:** upstream's `network_check` falls back to TCP when ping is filtered and continues when there is no terminal, so a CI runner without ICMP should not stop the install.
- **Upstream copies:** read only; none is in the diff.
- **Mockups and packs:** the task names no mockup and ran no pack stage.

## Correctness Pass Findings

1. **No `/healthz` check after enabling the service** (`install/spend-tracker-install.sh:93`). Confirmed. See issue 1. Non-blocking.
2. **A failed `build.func` download still prints success and `http://:7736`** (`ct/spend-tracker.sh:4`). The behaviour is confirmed by reading. The claim that PRD 003 forbids it is rejected: the PRD line is "The install step fails (for example, no internet access in the container) → the script stops with the shared scripts' error message, and never prints a URL". A failure to load the shared functions on the host happens before any container or install step. See issue 2.
3. **Errors from sourcing `/etc/spend-tracker.env` are ignored** (`install/spend-tracker-install.sh:65`). Confirmed by reading: `KEY = value` runs as a command, fails, and the wrapper carries on. See issue 3.
4. **The unofficial-source notice is cleared** (`ct/spend-tracker.sh:47`). Confirmed: `start` reaches `header_info` (`core/ui/menu.func:264`). See issue 4.
5. **A user-set `COMMUNITY_SCRIPTS_URL` is replaced** (`ct/spend-tracker.sh:44`). Confirmed as behaviour; it is the recorded design. Spec question, see issue 5.
6. **AT-100 runs only the install script** (`tests/acceptance/test_f11_proxmox_install.py:97`). Confirmed as a coverage limit, not a defect in this change. See issue 6.

## Issues

1. **Medium, non-blocking. A release whose `serve` crashes on start still ends with success and a URL.** Doesn't block: the PRD example and AT-100 cover a failing install step, no criterion asks for a health check at install (only at update, T039), and a working release is unaffected. Poll `http://127.0.0.1:7736/healthz` for a limited time after line 93. `test_install_script_names_the_port_only_for_the_service` must allow the new line, and AT-100 needs `:7736` kept out of failure output.
2. **Low, non-blocking. If `core/build.func` cannot be downloaded, the script prints "command not found" errors, then the success text and `http://:7736`.** Doesn't block: it is outside normal use (the script itself has just been fetched from the same host), nothing is created, and the two lines are upstream's bootstrap. Checking that `variables` is defined after line 4 would stop it.
3. **Medium, non-blocking. A mistake in the settings file, such as `SPEND_TRACKER_SECURE_COOKIES = true`, is skipped and the app starts without the setting.** Doesn't block: it needs a malformed manual edit of a file documented as shell syntax, the shipped example is correct, and the shell error is written to the service's journal. Fix: turn on `set -e` around the `.` line, then off again. `. file || exit 1`, suggested in the last round, is not enough, because `.` returns only the last command's status.
4. **Low, non-blocking. The unofficial-source notice is cleared before the user can read it.** So the recorded reason for printing it is not achieved in an interactive run. Doesn't block: no criterion or PRD line requires the notice.
5. **Low, non-blocking (spec question). A user-set `COMMUNITY_SCRIPTS_URL` is replaced.** Doesn't block: the plan and ADR-010 specify it, and a checkout's local `ct/` and `install/` folders still take priority. Already resolved in the decision log (T038 QA).
6. **Low, non-blocking. No test shows that the `ct` script prints no URL after a failed build.** Doesn't block: the host half cannot run without Proxmox (ADR-010), and upstream's `build_container` exits non-zero on a failed install by reading (plan assumption 7). AT-100 is frozen and must not be edited; a stubbed-function test would be a new one.

## Test Coverage Review

- **Criteria 6, 7 and 9** have tests or checks that pass here and would fail without the change. The menu and container creation part of 7 has no test, as ADR-010 accepts.
- **Criteria 1 to 5 and 8** rest on container tests that have never run. Reading the driver against the scripts and upstream copies found no further fault, but reading is not a run: the tests also load upstream's live functions and need the network.
- **Stand-ins (D-044):** no test defines one for an internal interface.

## Follow-ups

Candidate follow-up task: **harden the Proxmox scripts' failure paths** (issues 1 to 4). T039 edits the `ct` script and adds a health check, so it is a natural place. A test for issue 6 could go with it.

For the maintainer:

- Check the CI `docker` job: it is the first run of AT-096 to AT-100 and the service test.
- Try the installer on a real Proxmox server; it is not confirmed there.
- Compare both scripts with the community website's templates before submitting upstream. They were not supplied, and using the babybuddy scripts instead was the orchestrator's decision.
