# Spend Tracker

A free, self-hostable, single-user web app: upload credit card statement PDFs, see monthly
spending by category, review unusual payments, and get rule-based saving advice.

This repository is at the walking-skeleton stage: the app starts, serves a health check and
the designed page frame, and the whole toolchain (lint, types, build, tests, CI) works.

## Develop

```
uv sync
uv run spend-tracker serve
uv run pytest
```

The compiled stylesheet and vendored JavaScript are built, not committed:

```
uv run python scripts/build_assets.py
```

All checks run through `factory/validate all`.
