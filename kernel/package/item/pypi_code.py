from __future__ import annotations

import re
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Literal

from pydantic import Field

from kernel.util.path import IPath
from kernel.util.pip import IPip

from ._common import BasePackageItem
from ._kind import PackageItemKind


class PYPICode(BasePackageItem):
    """
    Source distribution of a PyPI package, unpacked.

    Args:
    ----------
        name (str):
            Unique within its kind
        package (str):
            Distribution name on the index
        version (str | None):
            Exact version; the latest when omitted, and the one fetched is returned by `fetch`

    Methods:
    ----------
        fetch (dict):
            unpacks the source tree into `dest`, without the archive's top-level directory,
            and returns `{"version": ..., "filename": ...}`

    """

    kind: Literal[PackageItemKind.PYPI_CODE] = PackageItemKind.PYPI_CODE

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

    def fetch(
        self,
        dest: Path,
    ) -> dict:
        with tempfile.TemporaryDirectory() as _tmp:
            _download: Path = IPath.resolve_dir(
                path=Path(_tmp) / "download",
                ensure=True,
            )
            _archives: list[Path] = IPip.download(
                path=_download,
                package=self.package,
                version=self.version,
                flags=["--no-binary=:all:"],
            )
            if len(_archives) != 1:
                _names: list[str] = [_p.name for _p in _archives]
                _msg: str = f"Expected one sdist for {self.package}, got: {_names}"
                raise RuntimeError(_msg)

            _archive: Path = _archives[0]
            _extract: Path = Path(_tmp) / "extract"
            self._extract(_archive, _extract)

            _tops: list[Path] = list(_extract.iterdir())
            if len(_tops) == 1 and _tops[0].is_dir():
                _top: Path = _tops[0]
            else:
                _top: Path = _extract

            for _item in _top.iterdir():
                shutil.move(str(_item), dest / _item.name)

        _stem: str = re.sub(
            r"\.(tar\.gz|tar\.bz2|tgz|zip)$",
            "",
            _archive.name,
        )
        return {
            "version": _stem.rsplit("-", 1)[-1],
            "filename": _archive.name,
        }

    def _extract(
        self,
        archive: Path,
        dest: Path,
    ) -> None:
        dest.mkdir(parents=True, exist_ok=True)
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as _zip:
                _zip.extractall(dest)
        else:
            with tarfile.open(archive) as _tar:
                _tar.extractall(dest, filter="data")
