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

## Where the version lives

The version is the newest release tag (`vX.Y.Z`). No file in the repository states it, and a
release commits nothing. The workflow raises the chosen part of the newest tag; before the first
release the version counts as 0.1.0, so the first release is 0.2.0 (minor), 0.1.1 (patch) or
1.0.0 (major). To see what the next release would be:

```
uv run python scripts/bump_version.py minor
```

The image is built with that version, which is what the app shows. A build from a clone
(`docker compose up -d --build`) has no release version and shows `v0.0.0`.

## What it does

1. Refuses to run from any branch but `main`.
2. Runs the same checks as CI, including the dependency audit. If anything fails, it stops.
3. Works out the new version from the release tags. A commit that is already released is refused.
4. Builds the Docker image for `linux/amd64` with that version and pushes it to GHCR as `X.Y.Z`
   and `latest`.
5. Tags the commit `vX.Y.Z` and pushes the tag.
6. Creates the GitHub Release with generated notes.

It releases the commit it was started on, the one the checks ran against. Only one release can
run at a time, and a running one is never cancelled.

Tick **dry_run** to try it: the checks run, the version is worked out and the image is built,
but nothing is pushed, tagged or released.

## Branch protection

`main` needs no exception for releases. The workflow pushes a tag and never a commit, so the
required `validate` check is not involved.

## Rolling back a bad release

1. Delete the GitHub Release.
2. Delete the tag: `git push --delete origin vX.Y.Z`.
3. Repoint the `latest` image tag at the previous version, or delete it.
4. Ship a fixed PATCH release.

Users can stay on the last good version by pinning `SPEND_TRACKER_VERSION`.

## Private repositories

A private repository gives a private image, so users must run `docker login ghcr.io` before
they pull it.
