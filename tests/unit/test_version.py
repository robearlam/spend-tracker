"""The running version comes from package metadata, with a safe fallback."""

import importlib.metadata

import pytest

from spend_tracker.version import get_version


def test_returns_the_metadata_version() -> None:
    assert get_version() == importlib.metadata.version("spend-tracker")


def test_falls_back_to_zero_when_not_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    def raiser(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr("spend_tracker.version.version", raiser)
    assert get_version() == "0.0.0"
