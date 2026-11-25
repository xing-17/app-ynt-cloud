from __future__ import annotations

import os

import pytest

from kernel.util.environ import IEnviron

_KEY = "YNT_TEST_ENVIRON_KEY"


@pytest.fixture(autouse=True)
def _clean_key(monkeypatch):
    # setenv first so monkeypatch records the original state and undoes leaks from `IEnviron.set`
    monkeypatch.setenv(_KEY, "")
    monkeypatch.delenv(_KEY)


class TestGet:
    def test_returns_existing_value(self, monkeypatch):
        monkeypatch.setenv(_KEY, "v")
        assert IEnviron.get(_KEY) == "v"

    def test_missing_returns_none_by_default(self):
        assert IEnviron.get(_KEY) is None

    def test_missing_returns_given_default(self):
        assert IEnviron.get(_KEY, "fallback") == "fallback"

    def test_existing_value_wins_over_default(self, monkeypatch):
        monkeypatch.setenv(_KEY, "v")
        assert IEnviron.get(_KEY, "fallback") == "v"

    def test_empty_value_is_not_treated_as_missing(self, monkeypatch):
        monkeypatch.setenv(_KEY, "")
        assert IEnviron.get(_KEY, "fallback") == ""


class TestSet:
    def test_sets_process_environment(self):
        IEnviron.set(_KEY, "v")
        assert os.environ[_KEY] == "v"

    def test_overwrites_existing_value(self, monkeypatch):
        monkeypatch.setenv(_KEY, "old")
        IEnviron.set(_KEY, "new")
        assert IEnviron.get(_KEY) == "new"

    def test_non_str_value_raises(self):
        with pytest.raises(TypeError):
            IEnviron.set(_KEY, 1)  # type: ignore[arg-type]


class TestToMapping:
    def test_contains_current_variables(self, monkeypatch):
        monkeypatch.setenv(_KEY, "v")
        assert IEnviron.to_mapping()[_KEY] == "v"

    def test_returns_plain_dict(self):
        assert type(IEnviron.to_mapping()) is dict

    def test_is_snapshot_copy(self, monkeypatch):
        monkeypatch.setenv(_KEY, "v")
        _mapping = IEnviron.to_mapping()
        _mapping[_KEY] = "changed"
        _mapping["YNT_TEST_ENVIRON_OTHER"] = "x"
        assert os.environ[_KEY] == "v"
        assert "YNT_TEST_ENVIRON_OTHER" not in os.environ

    def test_does_not_track_later_changes(self, monkeypatch):
        _mapping = IEnviron.to_mapping()
        monkeypatch.setenv(_KEY, "v")
        assert _KEY not in _mapping
