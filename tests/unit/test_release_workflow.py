"""Structural checks of the release workflow (it is never run by the factory)."""

import re
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
IMAGE = "ghcr.io/robearlam/spend-tracker"

Doc = dict[Any, Any]
Step = dict[str, Any]


@pytest.fixture
def workflow() -> Doc:
    return cast(Doc, yaml.safe_load(WORKFLOW.read_text(encoding="utf-8")))


def _steps(workflow: Doc, job: str) -> list[Step]:
    return cast(list[Step], workflow["jobs"][job]["steps"])


def _run(step: Step) -> str:
    return str(step.get("run", ""))


def _index(steps: list[Step], predicate: str) -> int:
    for position, step in enumerate(steps):
        if predicate in _run(step) or predicate in str(step.get("uses", "")):
            return position
    raise AssertionError(f"no step contains {predicate!r}")


def _triggers(workflow: Doc) -> Doc:
    # PyYAML reads the key `on` as the boolean True.
    return cast(Doc, workflow["on"] if "on" in workflow else workflow[True])


def test_only_trigger_is_workflow_dispatch(workflow: Doc) -> None:
    assert set(_triggers(workflow)) == {"workflow_dispatch"}


def test_bump_input_is_a_required_choice(workflow: Doc) -> None:
    triggers = _triggers(workflow)
    bump = triggers["workflow_dispatch"]["inputs"]["bump"]
    assert bump["type"] == "choice"
    assert bump["required"] is True
    assert bump["options"] == ["major", "minor", "patch"]


def test_dry_run_input_is_off_by_default(workflow: Doc) -> None:
    dry_run = _triggers(workflow)["workflow_dispatch"]["inputs"]["dry_run"]
    assert dry_run["type"] == "boolean"
    assert dry_run["default"] is False


def test_permissions_are_exactly_contents_and_packages_write(workflow: Doc) -> None:
    assert workflow["permissions"] == {"contents": "write", "packages": "write"}


def test_concurrency_does_not_cancel_a_running_release(workflow: Doc) -> None:
    concurrency = workflow["concurrency"]
    assert concurrency["group"]
    assert concurrency["cancel-in-progress"] is False


def test_release_job_needs_test(workflow: Doc) -> None:
    assert set(workflow["jobs"]) == {"test", "release"}
    needs = workflow["jobs"]["release"]["needs"]
    assert needs in ("test", ["test"])


def test_test_job_runs_validate_and_audit(workflow: Doc) -> None:
    steps = _steps(workflow, "test")
    assert any("factory/validate all" in _run(step) for step in steps)
    assert any("pip-audit" in _run(step) for step in steps)


def test_image_is_amd64_with_version_and_latest_tags(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    build = next(s for s in steps if "docker/build-push-action" in str(s.get("uses", "")))
    assert build["with"]["platforms"] == "linux/amd64"
    tags = str(build["with"]["tags"])
    assert re.search(re.escape(IMAGE) + r":\$\{\{ steps\.bump\.outputs\.version \}\}", tags)
    assert f"{IMAGE}:latest" in tags


def test_release_steps_run_in_order(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    order = [
        _index(steps, "bump_version.py"),
        _index(steps, "docker/build-push-action"),
        _index(steps, "git tag"),
        _index(steps, "gh release create"),
    ]
    assert order == sorted(order)
    assert len(set(order)) == len(order)


def test_release_never_commits_or_pushes_a_branch(workflow: Doc) -> None:
    """main is protected: a release pushes its tag and nothing else."""
    runs = [_run(step) for job in ("test", "release") for step in _steps(workflow, job)]
    assert not any("git commit" in run or "git add" in run for run in runs)
    pushes = [line.strip() for run in runs for line in run.splitlines() if "git push" in line]
    assert pushes == ['git push origin "v$VERSION"']


def test_release_is_refused_off_main_and_releases_the_tested_commit(workflow: Doc) -> None:
    first = _steps(workflow, "test")[0]
    assert '"$GITHUB_REF" != "refs/heads/main"' in _run(first)
    assert "exit 1" in _run(first)
    for job in ("test", "release"):
        checkout = next(s for s in _steps(workflow, job) if "actions/checkout" in s.get("uses", ""))
        assert "ref" not in checkout.get("with", {})


def test_release_checkout_fetches_the_tags(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    checkout = steps[_index(steps, "actions/checkout")]
    assert checkout["with"]["fetch-depth"] == 0


def test_image_is_built_with_the_release_version(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    build = steps[_index(steps, "docker/build-push-action")]
    assert build["with"]["build-args"] == "APP_VERSION=${{ steps.bump.outputs.version }}"


def test_dry_run_publishes_nothing(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    build = steps[_index(steps, "docker/build-push-action")]
    assert build["with"]["push"] == "${{ !inputs.dry_run }}"
    for predicate in ("docker/login-action", "git tag", "gh release create"):
        assert steps[_index(steps, predicate)]["if"] == "${{ !inputs.dry_run }}"


def test_bump_input_reaches_the_shell_through_env(workflow: Doc) -> None:
    steps = _steps(workflow, "release")
    for job in ("test", "release"):
        assert not any("${{ inputs." in _run(s) for s in _steps(workflow, job))
    bump = steps[_index(steps, "bump_version.py")]
    assert bump["env"]["BUMP"] == "${{ inputs.bump }}"


def test_third_party_actions_use_major_version_tags(workflow: Doc) -> None:
    for job in ("test", "release"):
        for step in _steps(workflow, job):
            if "uses" in step:
                assert re.search(r"@v\d+$", step["uses"]), step["uses"]


def test_only_the_github_token_secret_is_used() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert set(re.findall(r"secrets\.\w+", text)) == {"secrets.GITHUB_TOKEN"}


def test_ci_job_names_are_unchanged() -> None:
    ci = cast(Doc, yaml.safe_load(CI.read_text(encoding="utf-8")))
    assert {job["name"] for job in ci["jobs"].values()} == {"validate", "docker"}
