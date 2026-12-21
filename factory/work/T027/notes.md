# T027 notes

- Plan agent could not check CI on main (`gh` denied); the Build and QA agents couldn't either. CI-on-main is unverified. Ship must wait for the PR's `docker` job, which is the only real exercise of the Dockerfile and compose changes (no Docker in the sandbox).
- Build was blocked at first: the base-image digest can't be fetched (registry unreachable). Decision recorded: the digest pin is deferred, the `FROM` lines stay on tags with a pin comment, and there is no digest-pin test.
- Correctness pass: 4 findings, all nits. QA confirmed 1 (stale `backup.db`, Low) and 3 (`fnmatch` limits, Low). QA treated 2 (digest comment test) as intentional and mostly rejected 4 (IPv4 loopback vs `localhost`).
- QA verdict: Pass With Minor Issues. `factory/validate all` passed 5/5.

## Follow-ups
- Pin both `FROM` lines by multi-arch index digest and replace the comment-text test with a real `@sha256:` check.
- README: use `http://127.0.0.1:8000` and make the online backup not leave `backup.db` in the volume.
- Make the `.dockerignore` matcher in `tests/unit/test_docker_files.py` handle `**` and anchoring.
