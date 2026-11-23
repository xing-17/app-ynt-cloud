from __future__ import annotations

from pathlib import Path

import pytest

from kernel.util.path import IPath


class TestResolve:
    def test_returns_absolute_path(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        _path = IPath.resolve("a/../b")
        assert _path == (tmp_path / "b").resolve()

    def test_accepts_str_and_path(self, tmp_path):
        assert IPath.resolve(str(tmp_path)) == IPath.resolve(tmp_path)

    def test_expands_user_home(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        assert IPath.resolve("~/x") == (tmp_path / "x").resolve()

    def test_does_not_require_existence(self, tmp_path):
        _path = IPath.resolve(tmp_path / "missing")
        assert isinstance(_path, Path)
        assert not _path.exists()


class TestResolveFile:
    def test_missing_file_is_returned_by_default(self, tmp_path):
        _target = tmp_path / "a.txt"
        assert IPath.resolve_file(_target) == _target.resolve()
        assert not _target.exists()

    def test_check_passes_for_existing_file(self, tmp_path):
        _target = tmp_path / "a.txt"
        _target.touch()
        assert IPath.resolve_file(_target, check=True) == _target.resolve()

    def test_check_raises_for_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="File not found"):
            IPath.resolve_file(tmp_path / "a.txt", check=True)

    def test_check_raises_for_directory(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            IPath.resolve_file(tmp_path, check=True)

    def test_ensure_creates_missing_file(self, tmp_path):
        _target = tmp_path / "a.txt"
        IPath.resolve_file(_target, ensure=True)
        assert _target.is_file()

    def test_ensure_keeps_existing_content(self, tmp_path):
        _target = tmp_path / "a.txt"
        _target.write_text("keep")
        IPath.resolve_file(_target, ensure=True)
        assert _target.read_text() == "keep"

    def test_ensure_fails_without_parent_directory(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            IPath.resolve_file(tmp_path / "sub" / "a.txt", ensure=True)

    def test_check_runs_before_ensure(self, tmp_path):
        _target = tmp_path / "a.txt"
        with pytest.raises(FileNotFoundError):
            IPath.resolve_file(_target, check=True, ensure=True)
        assert not _target.exists()


class TestResolveDir:
    def test_missing_dir_is_returned_by_default(self, tmp_path):
        _target = tmp_path / "d"
        assert IPath.resolve_dir(_target) == _target.resolve()
        assert not _target.exists()

    def test_check_passes_for_existing_dir(self, tmp_path):
        assert IPath.resolve_dir(tmp_path, check=True) == tmp_path.resolve()

    def test_check_raises_for_missing_dir(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="Directory not found"):
            IPath.resolve_dir(tmp_path / "d", check=True)

    def test_check_raises_for_file(self, tmp_path):
        _target = tmp_path / "a.txt"
        _target.touch()
        with pytest.raises(FileNotFoundError):
            IPath.resolve_dir(_target, check=True)

    def test_ensure_creates_nested_dirs(self, tmp_path):
        _target = tmp_path / "a" / "b" / "c"
        IPath.resolve_dir(_target, ensure=True)
        assert _target.is_dir()

    def test_ensure_is_idempotent(self, tmp_path):
        _target = tmp_path / "d"
        IPath.resolve_dir(_target, ensure=True)
        IPath.resolve_dir(_target, ensure=True)
        assert _target.is_dir()

    def test_check_runs_before_ensure(self, tmp_path):
        _target = tmp_path / "d"
        with pytest.raises(FileNotFoundError):
            IPath.resolve_dir(_target, check=True, ensure=True)
        assert not _target.exists()
