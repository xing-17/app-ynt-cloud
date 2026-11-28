from __future__ import annotations

from pathlib import Path

import pytest

from kernel.runtime import ModuleLoad, ModuleLoadError


def _module(tmp_path: Path, source: str) -> Path:
    _path = tmp_path / "net" / "module.py"
    _path.parent.mkdir(parents=True)
    _path.write_text(source, encoding="utf-8")
    return _path


class TestModuleLoad:
    def test_returns_the_build_function(self, tmp_path):
        _path = _module(tmp_path, "def build(overlay, upstream):\n    return {'a': overlay}\n")
        assert ModuleLoad(path=_path).build("x", None) == {"a": "x"}

    def test_accepts_str_path(self, tmp_path):
        _path = _module(tmp_path, "def build(overlay, upstream):\n    return 1\n")
        assert ModuleLoad(path=str(_path)).build(None, None) == 1

    def test_imported_functions_are_not_counted(self, tmp_path):
        _path = _module(
            tmp_path,
            "from os.path import join\n\ndef build(overlay, upstream):\n    return join('a')\n",
        )
        assert ModuleLoad(path=_path).build(None, None) == "a"

    def test_classes_are_allowed(self, tmp_path):
        _path = _module(
            tmp_path,
            "class Helper:\n    pass\n\ndef build(overlay, upstream):\n    return Helper\n",
        )
        assert ModuleLoad(path=_path).build(None, None).__name__ == "Helper"

    def test_extra_functions_are_allowed(self, tmp_path):
        _path = _module(
            tmp_path,
            "def other():\n    return 1\n\n"
            "def _helper():\n    return 2\n\n"
            "def build(overlay, upstream):\n    return other() + _helper()\n",
        )
        assert ModuleLoad(path=_path).build(None, None) == 3

    def test_does_not_leak_into_sys_modules(self, tmp_path):
        import sys

        _path = _module(tmp_path, "def build(overlay, upstream):\n    return 1\n")
        _before = set(sys.modules)
        ModuleLoad(path=_path).build
        assert set(sys.modules) == _before


class TestModuleLoadRejects:
    def test_wrong_file_name(self, tmp_path):
        _path = tmp_path / "other.py"
        _path.write_text("def build(): ...\n")
        with pytest.raises(ModuleLoadError, match="must be 'module.py'"):
            ModuleLoad(path=_path).build

    def test_missing_file(self, tmp_path):
        with pytest.raises(ModuleLoadError, match="not found"):
            ModuleLoad(path=tmp_path / "module.py").build

    def test_no_build(self, tmp_path):
        _path = _module(tmp_path, "x = 1\n")
        with pytest.raises(ModuleLoadError, match="'build' must be defined"):
            ModuleLoad(path=_path).build

    def test_other_functions_without_build(self, tmp_path):
        _path = _module(tmp_path, "def deploy(): ...\n\ndef _helper(): ...\n")
        with pytest.raises(ModuleLoadError, match="'build' must be defined.*deploy"):
            ModuleLoad(path=_path).build

    def test_imported_build_is_not_counted(self, tmp_path):
        _path = _module(tmp_path, "from os.path import join as build\n")
        with pytest.raises(ModuleLoadError, match="'build' must be defined"):
            ModuleLoad(path=_path).build

    def test_build_with_wrong_signature(self, tmp_path):
        _path = _module(tmp_path, "def build(overlay): ...\n")
        with pytest.raises(ModuleLoadError, match="must accept"):
            ModuleLoad(path=_path).build

    def test_import_error_is_wrapped(self, tmp_path):
        _path = _module(tmp_path, "import not_a_real_package_xyz\n\ndef build(): ...\n")
        with pytest.raises(ModuleLoadError, match="Failed to import"):
            ModuleLoad(path=_path).build
