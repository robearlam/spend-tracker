# Security policy

## Reporting a vulnerability

Please report vulnerabilities privately using GitHub's "Report a vulnerability" button on the
Security tab of `robearlam/spend-tracker`. Do not open a public issue for a security problem.

Include:

- what you found and the steps to reproduce it;
- the version you tested (shown in the app's footer);
- the impact you expect.

Never attach real statements or any personal financial data. Describe the problem, or use
fictional data such as the output of `uv run python scripts/make_sample_statements.py <folder>`.

## Supported versions

Only the latest release receives security fixes. Upgrade with
`docker compose pull && docker compose up -d`.
