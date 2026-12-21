# T031 notes

- Build: commit d8552a7. Digest pin not done (registry fetch denied in sandbox); plan's fallback used. Follow-up below.
- Correctness pass: 6 findings, all nits (matcher backslash/`a**b`; `.env` not recursive in .dockerignore; stdout-redirect backup may capture compose output; `&&` split before shlex in README test; brittle README test count; stale /tmp backup file). Passed to QA as carry-forwards.

## Follow-ups
- Pin `python:3.12-slim` by `@sha256:` digest in the Dockerfile (needs registry access) and swap the comment test for a digest test.
