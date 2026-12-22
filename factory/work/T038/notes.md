# T038 notes

## Earlier parks

Parked twice because `data/upstream/` was absent. The maintainer has since supplied it
(`ProxmoxVE/` and `core/`).

## Plan

- The annotated `ct`/`install` templates ADR-010 lists are not in the supplied copies (upstream
  keeps them on its website). Decided to use the existing babybuddy scripts as the reference,
  as upstream's contribution guide advises. Orchestrator's call, not maintainer-approved.
- Planner's upstream differences are in `factory/decisions.md`; Build amended ADR-010.

## Correctness pass and QA

- Round 1: 5 findings, all confirmed by QA, none blocking. QA found one blocking issue itself
  (test driver used a login shell); fixed in fb4757e.
- Round 2: 6 findings; QA confirmed the behaviour, none blocking (Pass With Minor Issues).

## Could not verify

- Container tests AT-096 to AT-100 and the service test have never run (no Docker). CI's `docker`
  job is their first run and is not the required check: read its result.
- Real Proxmox; the website templates.

## Carry-forward to T039

- Save and restore the release helper's pending marker as well as the version file.

## Follow-ups

- Harden the installer's failure paths (fits T039): poll `/healthz` after install and fail if it
  never answers (keep the port out of failure output); stop the `ct` script if the shared
  functions fail to load; fail on errors in `/etc/spend-tracker.env` (`set -e` around the source);
  keep the unofficial-source notice on screen.
