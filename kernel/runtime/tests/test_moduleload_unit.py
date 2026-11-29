from __future__ import annotations

import sys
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


class TestModuleLoadAsPackage:
    @pytest.fixture(autouse=True)
    def _clean_sys_modules(self):
        yield
        for _name in [n for n in sys.modules if n.startswith("_module_")]:
            del sys.modules[_name]

    @staticmethod
    def _write(path: Path, source: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        return path

    def test_is_registered_in_sys_modules_with_its_package(self, tmp_path):
        _path = _module(tmp_path, "def build(overlay, upstream):\n    return 1\n")
        _build = ModuleLoad(path=_path).build
        _name = _build.__module__
        assert _name.endswith(".module") and _name in sys.modules
        assert sys.modules[_name.rpartition(".")[0]].__path__ == [str(_path.parent)]

    def test_relative_import_of_a_sibling_file(self, tmp_path):
        _path = _module(
            tmp_path,
            "from .helper import X\n\ndef build(overlay, upstream):\n    return X\n",
        )
        self._write(_path.parent / "helper.py", "X = 7\n")
        assert ModuleLoad(path=_path).build(None, None) == 7

    def test_relative_import_from_nested_subpackages(self, tmp_path):
        _path = _module(
            tmp_path,
            "from .sub.deep.helper import X\n\ndef build(overlay, upstream):\n    return X\n",
        )
        self._write(_path.parent / "sub/__init__.py", "")
        self._write(_path.parent / "sub/deep/__init__.py", "")
        self._write(_path.parent / "sub/deep/helper.py", "from ..shared import Y\nX = Y + 1\n")
        self._write(_path.parent / "sub/shared.py", "Y = 1\n")
        assert ModuleLoad(path=_path).build(None, None) == 2

    def test_works_without_init_file(self, tmp_path):
        _path = _module(tmp_path, "def build(overlay, upstream):\n    return 1\n")
        assert not (_path.parent / "__init__.py").exists()
        assert ModuleLoad(path=_path).build(None, None) == 1

    def test_init_file_runs_and_is_importable(self, tmp_path):
        _path = _module(
            tmp_path,
            "from . import FLAG\n\ndef build(overlay, upstream):\n    return FLAG\n",
        )
        self._write(_path.parent / "__init__.py", "FLAG = 'from-init'\n")
        assert ModuleLoad(path=_path).build(None, None) == "from-init"

    def test_dataclass_with_future_annotations(self, tmp_path):
        _path = _module(
            tmp_path,
            "from __future__ import annotations\n"
            "from dataclasses import dataclass\n\n"
            "@dataclass\nclass A:\n    x: int = 1\n\n"
            "def build(overlay, upstream):\n    return A().x\n",
        )
        assert ModuleLoad(path=_path).build(None, None) == 1

    def test_classes_defined_in_the_file_can_be_pickled(self, tmp_path):
        _path = _module(
            tmp_path,
            "import pickle\n\nclass A:\n    pass\n\n"
            "def build(overlay, upstream):\n    return type(pickle.loads(pickle.dumps(A()))).__name__\n",
        )
        assert ModuleLoad(path=_path).build(None, None) == "A"

    def test_loading_again_reads_edited_files(self, tmp_path):
        _path = _module(
            tmp_path,
            "from .helper import X\n\ndef build(overlay, upstream):\n    return X\n",
        )
        _helper = self._write(_path.parent / "helper.py", "X = 1\n")
        assert ModuleLoad(path=_path).build(None, None) == 1
        _helper.write_text("X = 20\n", encoding="utf-8")  # size differs, so no stale .pyc
        assert ModuleLoad(path=_path).build(None, None) == 20

    def test_same_named_directories_do_not_collide(self, tmp_path):
        _a = self._write(
            tmp_path / "a/net/module.py", "from .v import V\ndef build(o, u):\n    return V\n"
        )
        _b = self._write(
            tmp_path / "b/net/module.py", "from .v import V\ndef build(o, u):\n    return V\n"
        )
        self._write(_a.parent / "v.py", "V = 'a'\n")
        self._write(_b.parent / "v.py", "V = 'b'\n")
        _build_a = ModuleLoad(path=_a).build
        _build_b = ModuleLoad(path=_b).build
        assert (_build_a(None, None), _build_b(None, None)) == ("a", "b")

    def test_failed_load_leaves_nothing_in_sys_modules(self, tmp_path):
        _path = _module(tmp_path, "from .helper import X\n\ndef build(o, u): ...\n")
        self._write(_path.parent / "helper.py", "raise RuntimeError('boom')\n")
        with pytest.raises(ModuleLoadError, match="boom"):
            ModuleLoad(path=_path).build
        assert [n for n in sys.modules if n.startswith("_module_")] == []

    def test_rejected_module_leaves_nothing_in_sys_modules(self, tmp_path):
        _path = _module(tmp_path, "x = 1\n")
        with pytest.raises(ModuleLoadError, match="'build' must be defined"):
            ModuleLoad(path=_path).build
        assert [n for n in sys.modules if n.startswith("_module_")] == []

    def test_sibling_is_not_importable_by_absolute_name(self, tmp_path):
        _path = _module(
            tmp_path,
            "from helper import X\n\ndef build(overlay, upstream):\n    return X\n",
        )
        self._write(_path.parent / "helper.py", "X = 1\n")
        with pytest.raises(ModuleLoadError, match="Failed to import"):
            ModuleLoad(path=_path).build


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
