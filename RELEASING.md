# Releasing Spend Tracker

Releases are cut by hand with the **Release** GitHub Actions workflow. The factory writes this
workflow but never runs it: only the maintainer does.

## Choosing the bump

- **MAJOR** (2.0.0): a change that breaks existing installs or needs manual steps to upgrade.
- **MINOR** (1.3.0): new features that keep working with existing data.
- **PATCH** (1.2.1): bug fixes and small improvements only.

## Before you release

Check the repository for names that must not be public. Keep a local file called
`.hygiene-denylist` in the project root, with one term per line (the real brands, banks and
people you want kept out). The file is git-ignored: never commit it. Then run:

```
uv run python scripts/check_repo_hygiene.py
```

It must print `Repository hygiene: clean`. CI cannot do this check, because the denylist is
not in the repository; it prints a warning there instead.

## Running it

1. Open the repository on GitHub and choose **Actions**.
2. Choose **Release** in the list of workflows.
3. Choose **Run workflow**, pick a bump, and start it.

## What it does

1. Runs the same checks as CI, including the dependency audit. If anything fails, it stops.
2. Checks out `main` with its full history, whichever branch you started it from.
3. Raises the version in `pyproject.toml` and refreshes `uv.lock`.
4. Commits `Release vX.Y.Z` and tags it `vX.Y.Z`.
5. Pushes the commit and the tag together.
6. Builds the Docker image for `linux/amd64` and pushes it to GHCR as `X.Y.Z` and `latest`.
7. Creates the GitHub Release with generated notes.

Only one release can run at a time, and a running one is never cancelled.

## Branch protection

`main` must allow GitHub Actions to push the version commit. The required `validate` check does
not run on that commit before it lands, so the workflow needs a bypass in the branch rules.

## Rolling back a bad release

1. Delete the GitHub Release.
2. Delete the tag: `git push --delete origin vX.Y.Z`.
3. Repoint the `latest` image tag at the previous version, or delete it.
4. Ship a fixed PATCH release.

Users can stay on the last good version by pinning `SPEND_TRACKER_VERSION`.

## Private repositories

A private repository gives a private image, so users must run `docker login ghcr.io` before
they pull it.
