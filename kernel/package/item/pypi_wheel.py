from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import Field

from kernel.util.pip import IPip

from ._common import BasePackageItem
from ._kind import PackageItemKind


class PYPIWheel(BasePackageItem):
    """
    Wheel of a PyPI package for one target interpreter and platform.

    The target is explicit so the result never depends on the machine fetching it.

    Args:
    ----------
        name (str):
            Unique within its kind; should include the target, since the same
            package is a different item for another interpreter or platform
        package (str):
            Distribution name on the index
        version (str | None):
            Exact version; the latest when omitted, and the one fetched is returned by `fetch`
        py_version (str):
            Target Python, e.g. `3.11`
        platform (str):
            Target pip platform tag, e.g. `manylinux2014_x86_64`

    Methods:
    ----------
        fetch (dict):
            writes the single `.whl` file into `dest` and returns `{"version": ..., "filename": ...}`

    """

    kind: Literal[PackageItemKind.PYPI_WHEEL] = PackageItemKind.PYPI_WHEEL

    package: str = Field(
        ...,
        pattern=IPip.package_pattern,
        description="Distribution name on the index",
    )
    version: str | None = Field(
        None,
        pattern=IPip.version_pattern,
        description="Exact version; the latest when omitted",
    )
    py_version: str = Field(
        ...,
        pattern=r"^\d+\.\d+$",
        description="Target Python, e.g. '3.11'",
    )
    platform: str = Field(
        ...,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._]*$",
        description="Target pip platform tag, e.g. 'manylinux2014_x86_64'",
    )

    def fetch(
        self,
        dest: Path,
    ) -> dict:
        with tempfile.TemporaryDirectory() as _tmp:
            _files: list[Path] = IPip.download(
                path=_tmp,
                package=self.package,
                version=self.version,
                flags=[
                    "--only-binary=:all:",
                    "--python-version",
                    self.py_version,
                    "--platform",
                    self.platform,
                ],
            )
            if len(_files) != 1:
                _names: list[str] = [_p.name for _p in _files]
                _msg: str = f"Expected one wheel for {self.package}, got: {_names}"
                raise RuntimeError(_msg)

            _wheel: Path = _files[0]
            _wheel_version: str = self._resolve_wheel_version(_wheel)
            shutil.move(str(_wheel), dest / _wheel.name)

        return {
            "version": _wheel_version,
            "filename": _wheel.name,
        }

    def _resolve_wheel_version(
        self,
        file: Path,
    ) -> str:
        try:
            return file.name.split("-")[1]
        except IndexError as _err:
            _msg: str = f"Failed to resolve wheel name from {file}: {_err}"
            raise RuntimeError(_msg) from _err
