from __future__ import annotations

import hashlib
import importlib
import importlib.machinery
import importlib.util
import inspect
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from kernel.util.path import IPath

from ._errors import ModuleLoadError

Build = Callable[..., Any]


class ModuleLoad(BaseModel):
    """
    Load `module.py` as part of its directory, treated as a package, and expose its
    `build` function.

    The file must define a function, `build`, which accepts `(context, upstream)`;
    other functions and classes are allowed, imported ones are not counted.
    Loading happens on construction, so a bad file raises ModuleLoadError there.

    The directory is a package even without `__init__.py`, which runs first when present,
    so relative imports reach files and subpackages beside `module.py`, e.g.
    `from .sub import helper`. Absolute imports of them do not work, since the directory is
    not on `sys.path`. The package and its submodules are registered in `sys.modules` under
    a name unique to the directory, which dataclasses and pickle need; they are replaced on
    every load, so edited files are read again, and removed when loading fails.

    Attributes:
    ----------
        path (Path):
            Path of `module.py`; a str is accepted and the path is resolved
        build (Build):
            The `build` function defined by the file

    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )
    path: Path = Field(
        ...,
        description="Path of module.py",
    )
    _build: Build = PrivateAttr(default=None)

    @property
    def build(self) -> Build:
        return self._build

    def model_post_init(
        self,
        __context: Any,
    ) -> None:
        _path: Path = IPath.resolve(self.path)
        self._build = self._load(_path)

    @staticmethod
    def _load(path: Path) -> Build:
        if path.name != "module.py":
            _msg: str = f"Module file must be 'module.py': {path}"
            raise ModuleLoadError(_msg)
        if not path.is_file():
            _msg: str = f"Module file not found: {path}"
            raise ModuleLoadError(_msg)

        _package: str = ModuleLoad._package_name(path.parent)
        ModuleLoad._purge(_package)
        try:
            _module: ModuleType = ModuleLoad._import(path, _package)
            return ModuleLoad._pick_build(_module, path)
        except ModuleLoadError:
            ModuleLoad._purge(_package)
            raise

    @staticmethod
    def _package_name(directory: Path) -> str:
        # Hashed so that same-named directories under different parents do not collide
        _digest: str = hashlib.sha1(str(directory).encode()).hexdigest()[:8]
        _stem: str = re.sub(r"\W", "_", directory.name)
        return f"_module_{_stem}_{_digest}"

    @staticmethod
    def _purge(package: str) -> None:
        for _name in list(sys.modules):
            if _name == package or _name.startswith(f"{package}."):
                del sys.modules[_name]

    @staticmethod
    def _import(
        path: Path,
        package: str,
    ) -> ModuleType:
        _directory: Path = path.parent
        _init: Path = _directory / "__init__.py"
        if _init.is_file():
            _spec = importlib.util.spec_from_file_location(
                name=package,
                location=_init,
                submodule_search_locations=[str(_directory)],
            )
        else:
            _spec = importlib.machinery.ModuleSpec(
                name=package,
                loader=None,
                is_package=True,
            )
            _spec.submodule_search_locations = [str(_directory)]

        try:
            _pkg: ModuleType = importlib.util.module_from_spec(_spec)
            sys.modules[package] = _pkg
            if _spec.loader is not None:
                _spec.loader.exec_module(_pkg)
            # Files written moments ago may be missing from the finder caches
            importlib.invalidate_caches()
            return importlib.import_module(f"{package}.module")
        except Exception as e:
            _msg: str = f"Failed to import {path}: {e}"
            raise ModuleLoadError(_msg) from e

    @staticmethod
    def _pick_build(
        _module: ModuleType,
        path: Path,
    ) -> Build:
        # Collect all functions defined in the module itself (not imported)
        _defined: list[str] = []
        for _name, _fn in inspect.getmembers(_module, inspect.isfunction):
            if _fn.__module__ == _module.__name__:
                _defined.append(_name)

        # Ensure that 'build' is defined
        if "build" not in _defined:
            _msg: str = f"'build' must be defined in {path}, found: {_defined}"
            raise ModuleLoadError(_msg)
        try:
            inspect.signature(_module.build).bind(None, None)
        except TypeError as e:
            _msg: str = f"{path}: 'build' must accept (context, upstream): {e}"
            raise ModuleLoadError(_msg) from e
        return _module.build
