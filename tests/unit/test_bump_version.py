import ast
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

bump_version = importlib.import_module("scripts.bump_version")
SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "bump_version.py"

SAMPLE = (
    "# header\n"
    '# version = "9.9.9"\n'
    '[tool.x]\nversion = "5.0.0"\n'
    "[project]\n"
    'name = "example"\n'
    'version = "1.2.0"  # current\n'
    "[tool.y]\n"
    'version = "6.0.0"\n'
)


@pytest.mark.parametrize(
    ("version", "part", "expected"),
    [
        ("0.1.0", "minor", "0.2.0"),
        ("1.2.0", "minor", "1.3.0"),
        ("1.3.0", "patch", "1.3.1"),
        ("1.3.0", "major", "2.0.0"),
        ("1.9.9", "minor", "1.10.0"),
        ("1.2.10", "patch", "1.2.11"),
        ("9.9.9", "major", "10.0.0"),
        ("9.9.9", "patch", "9.9.10"),
    ],
)
def test_bump(version: str, part: str, expected: str) -> None:
    assert bump_version.bump(version, part) == expected


@pytest.mark.parametrize(
    "version",
    [
        "1.2",
        "1.2.3.4",
        "1.2.x",
        "v1.2.3",
        "1.2.3-rc1",
        "-1.2.3",
        "",
        " ",
        "01.2.3",
        "1.2.3 ",
        "\u0661.2.3",
    ],
)
def test_bad_version_is_refused(version: str) -> None:
    with pytest.raises(ValueError, match="three whole numbers"):
        bump_version.bump(version, "minor")


@pytest.mark.parametrize("part", ["foo", "Minor", ""])
def test_bad_part_is_refused(part: str) -> None:
    with pytest.raises(ValueError, match="major, minor, patch"):
        bump_version.bump("1.2.3", part)


def test_only_the_project_version_line_changes(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(SAMPLE, encoding="utf-8")
    assert bump_version.bump_pyproject(path, "minor") == "1.3.0"
    assert path.read_text(encoding="utf-8") == SAMPLE.replace(
        'version = "1.2.0"  # current', 'version = "1.3.0"  # current'
    )


def test_crlf_and_missing_trailing_newline_are_preserved(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    original = b'[project]\r\nname = "x"\r\nversion = "1.2.0"'
    path.write_bytes(original)
    bump_version.bump_pyproject(path, "patch")
    assert path.read_bytes() == b'[project]\r\nname = "x"\r\nversion = "1.2.1"'


@pytest.mark.parametrize(
    "content",
    ['[tool.x]\nversion = "1.0.0"\n', '[project]\nname = "x"\n', ""],
)
def test_missing_project_version_is_refused(tmp_path: Path, content: str) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="no double-quoted version"):
        bump_version.bump_pyproject(path, "minor")
    assert path.read_text(encoding="utf-8") == content


def test_cli_prints_only_the_new_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(SAMPLE, encoding="utf-8")
    assert bump_version.main(["minor", "--file", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.out == "1.3.0\n"
    assert captured.err == ""
    old, new = SAMPLE.splitlines(), path.read_text(encoding="utf-8").splitlines()
    assert sum(a != b for a, b in zip(old, new, strict=True)) == 1


def test_cli_reports_errors_on_stderr(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "pyproject.toml"
    bad.write_text('[project]\nversion = "1.2"\n', encoding="utf-8")
    assert bump_version.main(["minor", "--file", str(bad)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("bump_version: ")
    assert bump_version.main(["minor", "--file", str(tmp_path / "missing.toml")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "bump_version: " in captured.err


def test_cli_bad_part_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as exc:
        bump_version.main(["huge"])
    assert exc.value.code == 2


def test_script_runs_standalone(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nversion = "0.1.0"\n', encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - fixed interpreter and script path
        [sys.executable, "-I", str(SCRIPT), "patch", "--file", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout == "0.1.1\n"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed git command in a temporary repository
        ["git", "-c", "user.name=Test", "-c", "user.email=test@users.noreply.github.com", *args],  # noqa: S607
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _commit(repo: Path, message: str) -> None:
    _git(repo, "commit", "--allow-empty", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _commit(tmp_path, "first")
    return tmp_path


@pytest.mark.parametrize(
    ("part", "expected"), [("minor", "0.2.0"), ("patch", "0.1.1"), ("major", "1.0.0")]
)
def test_first_release_counts_from_0_1_0(repo: Path, part: str, expected: str) -> None:
    assert bump_version.next_from_tags(repo, part) == expected


def test_next_version_follows_the_highest_release_tag(repo: Path) -> None:
    _git(repo, "tag", "v1.9.0")
    _commit(repo, "second")
    _git(repo, "tag", "v1.10.0")
    _commit(repo, "third")
    assert bump_version.next_from_tags(repo, "minor") == "1.11.0"
    assert bump_version.next_from_tags(repo, "patch") == "1.10.1"
    assert bump_version.next_from_tags(repo, "major") == "2.0.0"


def test_annotated_tags_count(repo: Path) -> None:
    _git(repo, "tag", "-a", "v0.2.0", "-m", "v0.2.0")
    _commit(repo, "second")
    assert bump_version.next_from_tags(repo, "patch") == "0.2.1"


def test_tags_that_are_not_releases_are_ignored(repo: Path) -> None:
    for tag in ("v9", "v9.9", "9.9.9", "v9.9.9-rc1", "v09.1.1", "nightly"):
        _git(repo, "tag", tag)
    _commit(repo, "second")
    assert bump_version.next_from_tags(repo, "minor") == "0.2.0"


def test_an_already_released_commit_is_refused(repo: Path) -> None:
    _git(repo, "tag", "v1.2.3")
    with pytest.raises(ValueError, match=r"already released as v1\.2\.3"):
        bump_version.next_from_tags(repo, "patch")


def test_outside_a_repository_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="git"):
        bump_version.next_from_tags(tmp_path, "patch")


def test_next_from_tags_writes_nothing(repo: Path) -> None:
    (repo / "pyproject.toml").write_text(SAMPLE, encoding="utf-8")
    bump_version.next_from_tags(repo, "minor")
    assert (repo / "pyproject.toml").read_text(encoding="utf-8") == SAMPLE
    status = subprocess.run(
        ["git", "tag", "--list"],  # noqa: S607
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    assert status.stdout == ""


def test_cli_without_a_file_reads_the_repository_tags(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    _git(repo, "tag", "v2.0.0")
    _commit(repo, "second")
    monkeypatch.setattr(bump_version, "ROOT", repo)
    assert bump_version.main(["patch"]) == 0
    assert capsys.readouterr().out == "2.0.1\n"
    _git(repo, "tag", "v2.0.1")
    assert bump_version.main(["patch"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("bump_version: ")


def test_script_imports_only_the_standard_library() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    assert names <= set(sys.stdlib_module_names)
