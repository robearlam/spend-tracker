#!/usr/bin/env python3
"""Build the compiled stylesheet and copy the vendored JavaScript into the static folder.

Run with ``uv run python scripts/build_assets.py``. Node comes from the ``nodejs-wheel``
dev dependency, so nothing needs installing globally. Outputs (git-ignored):

* ``src/spend_tracker/web/static/css/app.css``
* ``src/spend_tracker/web/static/vendor/htmx.min.js`` and ``chart.umd.min.js``
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "spend_tracker" / "web" / "static"
CSS_OUT = STATIC / "css" / "app.css"
VENDOR = STATIC / "vendor"
VENDORED_FILES = {
    ROOT / "node_modules" / "htmx.org" / "dist" / "htmx.min.js": VENDOR / "htmx.min.js",
    ROOT / "node_modules" / "chart.js" / "dist" / "chart.umd.min.js": VENDOR / "chart.umd.min.js",
}


def _env() -> dict[str, str]:
    """Environment with the virtualenv's bin folder first, so npm finds node."""
    bin_dir = str(Path(sys.executable).parent)
    env = dict(os.environ)
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
    return env


def _run(*command: str) -> None:
    # The command is built from literals in this file; nothing external reaches it.
    subprocess.run(command, cwd=ROOT, env=_env(), check=True)  # noqa: S603


def _node_modules_current() -> bool:
    installed = ROOT / "node_modules" / ".package-lock.json"
    lock = ROOT / "package-lock.json"
    return installed.exists() and installed.stat().st_mtime >= lock.stat().st_mtime


def main() -> int:
    if not _node_modules_current():
        _run("npm", "ci", "--no-audit", "--no-fund")
    CSS_OUT.parent.mkdir(parents=True, exist_ok=True)
    _run(
        "npx",
        "--no-install",
        "@tailwindcss/cli",
        "-i",
        "frontend/app.css",
        "-o",
        str(CSS_OUT.relative_to(ROOT)),
        "--minify",
    )
    VENDOR.mkdir(parents=True, exist_ok=True)
    for source, destination in VENDORED_FILES.items():
        shutil.copyfile(source, destination)
    print(f"Built {CSS_OUT.relative_to(ROOT)} and {len(VENDORED_FILES)} vendored files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
