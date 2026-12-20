#!/usr/bin/env python3
"""Write three synthetic sample statements (layouts A, B and C) into a folder.

Usage: ``uv run python scripts/make_sample_statements.py <folder>``. The statements are fictional
and are the same ones the tests use.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # scripts run as `uv run python scripts/...` do not see `tests`

from tests.support import statements  # noqa: E402 - needs the project root on sys.path first


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write synthetic sample statements.")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    folder: Path = args.folder
    folder.mkdir(parents=True, exist_ok=True)
    written = [
        statements.layout_a(folder, "sample-layout-a.pdf"),
        statements.layout_b(folder, "sample-layout-b.pdf"),
        statements.layout_c(folder, "sample-layout-c.pdf"),
    ]
    for path in written:
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
