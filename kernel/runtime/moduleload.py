from __future__ import annotations

import importlib.util
import inspect
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from kernel.util.path import IPath

from ._errors import ModuleLoadError

Build = Callable[..., Any]


class ModuleLoad(BaseModel):
    """
    Load `module.py` and expose its `build` function.

    The file must define exactly one function, `build`, which accepts
    `(overlay, upstream)`; imported functions and classes are not counted.
    Loading happens on construction, so a bad file raises ModuleLoadError there.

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

        # Load the module from the given file path
        _spec = importlib.util.spec_from_file_location(
            name=f"_module_{path.parent.name}",
            location=path,
        )
        _module: ModuleType = importlib.util.module_from_spec(_spec)
        try:
            _spec.loader.exec_module(_module)
        except Exception as e:
            _msg: str = f"Failed to import {path}: {e}"
            raise ModuleLoadError(_msg) from e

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
            _msg: str = f"{path}: 'build' must accept (overlay, upstream): {e}"
            raise ModuleLoadError(_msg) from e
        return _module.build
