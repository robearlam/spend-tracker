"""The `.dockerignore` matcher used by the Docker file checks."""

import pytest

from tests.support.dockerignore import is_ignored, read_patterns


@pytest.mark.parametrize(
    ("patterns", "path", "expected"),
    [
        (["**/*.db"], "a.db", True),
        (["**/*.db"], "x/y/a.db", True),
        (["**/*.db"], "x/y/a.txt", False),
        (["*.db"], "a.db", True),
        (["*.db"], "src/a.db", False),
        (["/tests"], "tests", True),
        (["/tests"], "tests/unit/x.py", True),
        (["/tests"], "src/tests/x.py", False),
        (["tests"], "src/tests/x.py", False),
        ([".env.*", "!.env.example"], ".env.example", False),
        ([".env.*", "!.env.example"], ".env.local", True),
        (["!.env.example", ".env.*"], ".env.example", True),
        (["node_modules"], "node_modules/a/b.js", True),
        (["a?c"], "abc", True),
        (["a?c"], "a/c", False),
        (["docs/**"], "docs/a/b.md", True),
        (["docs/**"], "other/docs/a.md", False),
        (["src/*/x.py"], "src/a/b/x.py", False),
        (["src/**/x.py"], "src/a/b/x.py", True),
        (["src/**/x.py"], "src/x.py", True),
        (["**/__pycache__"], "src/pkg/__pycache__/m.pyc", True),
    ],
)
def test_matcher_follows_docker_rules(patterns: list[str], path: str, expected: bool) -> None:
    assert is_ignored(path, patterns) is expected


def test_read_patterns_drops_comments_and_blank_lines() -> None:
    text = "# comment\n\n  .git  \n*.db\n   \n"
    assert read_patterns(text) == [".git", "*.db"]
