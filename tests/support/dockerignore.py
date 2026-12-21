"""A `.dockerignore` matcher that follows Docker's rules (moby `patternmatcher`).

Patterns are relative to the context root (a leading `/` is the same as none). `*` and `?` do
not cross `/`, `**` matches any number of directories (including none), a pattern that matches
a directory excludes everything in it, `!` re-includes, and the last matching pattern wins.
"""

import re


def read_patterns(text: str) -> list[str]:
    """Strip lines and drop blanks and `#` comments."""
    patterns: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            patterns.append(line)
    return patterns


def _clean(pattern: str) -> str:
    cleaned = re.sub(r"/{2,}", "/", pattern)
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.lstrip("/")
    return cleaned.rstrip("/")


def pattern_regex(pattern: str) -> re.Pattern[str]:
    """Translate one (non-negated) pattern into a full-match regular expression."""
    glob = _clean(pattern)
    out: list[str] = []
    i = 0
    while i < len(glob):
        char = glob[i]
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif char == "*":
            out.append("[^/]*")
            i += 1
        elif char == "?":
            out.append("[^/]")
            i += 1
        elif char == "[" and (close := glob.find("]", i + 2)) != -1:
            body = glob[i + 1 : close]
            if body.startswith("!"):
                body = "^" + body[1:]
            out.append("[" + body.replace("\\", "\\\\") + "]")
            i = close + 1
        else:
            out.append(re.escape(char))
            i += 1
    return re.compile("".join(out))


def is_ignored(path: str, patterns: list[str]) -> bool:
    """Whether `path` (relative, `/`-separated) is excluded from the build context."""
    parts = path.strip("/").split("/")
    prefixes = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    ignored = False
    for pattern in patterns:
        negated = pattern.startswith("!")
        regex = pattern_regex(pattern[1:] if negated else pattern)
        if any(regex.fullmatch(prefix) for prefix in prefixes):
            ignored = not negated
    return ignored
