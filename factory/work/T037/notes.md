# T037 notes

## Correctness pass
Three findings. QA confirmed 1 (published `latest` image still on 8000 until a release) and 2
(existing Docker installs that only pull become unreachable) as non-blocking spec questions,
and rejected 3 (GHCR package visibility). Resolutions are in `qa.md`.

## Unverified
Docker tests (AT-051 to AT-053, AT-092, AT-093) did not run locally; CI's `docker` job runs them.

## For the maintainer at release time
- Release soon after merge: until then a fresh clone's `docker compose up -d` does not answer on 7736.
- Existing installs need the new compose mapping, so consider a MAJOR bump (`RELEASING.md`).
- Check the GHCR package is public once the repository is.

## Follow-ups
- Unit test for the port in the `Dockerfile` health check URL (nothing checks it without Docker).
