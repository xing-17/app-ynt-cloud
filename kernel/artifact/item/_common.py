from __future__ import annotations

import json
import re
import shutil
import tempfile
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar, Mapping, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from kernel.util.path import IPath
from kernel.util.time import ITime


class ArtifactKind(StrEnum):
    """
    Artifact kinds supported by the system.

    Values:
    ----------
        GITHUB_REPO : str
            GitHub repository artifact
        PYPI_WHEEL : str
            PyPI wheel artifact
        PYPI_CODE : str
            PyPI source distribution artifact

    """

    GITHUB_REPO = "GITHUB_REPO"
    PYPI_WHEEL = "PYPI_WHEEL"
    PYPI_CODE = "PYPI_CODE"

    @classmethod
    def from_str(
        cls,
        value: str,
    ) -> ArtifactKind:
        try:
            return cls(value.upper())
        except ValueError:
            raise ValueError(f"Unknown artifact kind: {value}") from None


class BaseArtifact(BaseModel):
    """
    One artifact, stored in its own directory; created and placed by an `ArtifactStore`.

    Subclasses narrow `kind` to a `Literal` so a union of artifacts can be
    discriminated on it, and implement `_fetch`.

    Attributes:
    ----------
        metafile_path (Path):
            `<path>/.artifact.json`, written last, so its presence marks a complete fetch
        content_path (Path):
            `<path>/.artifact`, the payload

    Args:
    ----------
        name (str):
            Unique within its kind; single path segment
        path (Path):
            Directory owning this artifact, normally `<root>/<kind>/<name>`;
            local state, not part of the serialized description

    Methods:
    ----------
        resolve (Path):
            fetches the artifact into `path` unless already there and returns `content_path`
        to_mapping (dict):
            JSON-compatible description of the artifact, without `path`
        from_mapping (BaseArtifact):
            inverse of `to_mapping` on the class it is called on, with `path` supplied;
            `kind` may be omitted on a concrete class. Use `Artifact.from_mapping` when
            the class is not known
        put_metafile (None):
            writes the metafile into a directory

    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )
    metafile: ClassVar[str] = ".artifact.json"
    content: ClassVar[str] = ".artifact"
    _name_regex: ClassVar[re.Pattern] = re.compile(r"^\w[\w.-]*$")

    name: str = Field(
        ...,
        description="artifact name, unique within its kind",
    )
    kind: ArtifactKind = Field(
        ...,
        description="artifact kind",
    )
    path: Path = Field(
        ...,
        exclude=True,
        description="directory owning this artifact",
    )

    @classmethod
    def from_mapping(
        cls,
        data: Mapping[str, Any],
        path: str | Path,
    ) -> Self:
        return cls.model_validate({**data, "path": path})

    @field_validator("name")
    @classmethod
    def _validate_name(
        cls,
        value: str,
    ) -> str:
        if not cls._name_regex.fullmatch(value):
            raise ValueError(f"Invalid name: {value}")
        return value

    @field_validator("path")
    @classmethod
    def _resolve_path(
        cls,
        value: Path,
    ) -> Path:
        return IPath.resolve(value)

    @property
    def metafile_path(self) -> Path:
        return self.path / self.metafile

    @property
    def content_path(self) -> Path:
        return self.path / self.content

    def resolve(self) -> Path:
        if self.metafile_path.is_file():
            return self.content_path

        # Build beside the target so a failed fetch never leaves a partial directory
        _parent: Path = IPath.resolve_dir(self.path.parent, ensure=True)
        _tmp: Path = Path(tempfile.mkdtemp(prefix=".tmp-", dir=_parent))
        try:
            _content: Path = _tmp / self.content
            _content.mkdir()
            _resolved: dict = self._fetch(_content)
            self.put_metafile(_tmp, _resolved)
            if self.path.exists():
                shutil.rmtree(self.path)
            _tmp.rename(self.path)
        finally:
            shutil.rmtree(_tmp, ignore_errors=True)
        return self.content_path

    def _fetch(
        self,
        path: Path,
    ) -> dict:
        """Fill `path` and return facts learned on the way, e.g. a commit sha."""
        raise NotImplementedError

    def to_mapping(self) -> dict:
        return self.model_dump(mode="json")

    def put_metafile(
        self,
        path: Path,
        resolved: dict,
    ) -> None:
        _meta: dict = {
            "artifact": self.to_mapping(),
            "resolved": resolved,
            "fetched_at": ITime.current_datetime("UTC").isoformat(),
        }
        _dumped: str = json.dumps(
            _meta,
            indent=2,
            ensure_ascii=False,
        )
        _path: Path = path / self.metafile
        _path.write_text(_dumped, encoding="utf-8")
