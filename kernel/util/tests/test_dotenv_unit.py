from __future__ import annotations

import os
from pathlib import Path

import pytest

from kernel.util.dotenv import IDotenv


class TestRead:
    def test_missing_file_returns_empty(self, tmp_path: Path):
        assert IDotenv.read(tmp_path / "none.env") == {}

    def test_reads_key_values(self, tmp_path: Path):
        _file = tmp_path / "a.env"
        _file.write_text("A=1\nB='two words'\n# comment\n\nexport C=3\n")
        assert IDotenv.read(_file) == {"A": "1", "B": "two words", "C": "3"}

    def test_empty_value_is_kept(self, tmp_path: Path):
        _file = tmp_path / "a.env"
        _file.write_text("A=\n")
        assert IDotenv.read(_file) == {"A": ""}

    def test_key_without_equals_is_skipped(self, tmp_path: Path):
        _file = tmp_path / "a.env"
        _file.write_text("LONELY\nA=1\n")
        assert IDotenv.read(_file) == {"A": "1"}

    def test_does_not_interpolate_or_touch_process_env(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("YNT_TEST_DOTENV_BASE", "x")
        monkeypatch.delenv("YNT_TEST_DOTENV_KEY", raising=False)
        _file = tmp_path / "a.env"
        _file.write_text("YNT_TEST_DOTENV_KEY=${YNT_TEST_DOTENV_BASE}/y\n")
        assert IDotenv.read(_file) == {"YNT_TEST_DOTENV_KEY": "${YNT_TEST_DOTENV_BASE}/y"}
        assert "YNT_TEST_DOTENV_KEY" not in os.environ

    def test_directory_raises(self, tmp_path: Path):
        with pytest.raises(IsADirectoryError):
            IDotenv.read(tmp_path)
