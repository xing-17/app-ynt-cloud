from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Mapping, Union

from pydantic import Field, TypeAdapter

from kernel.artifact.item._common import ArtifactKind, BaseArtifact
from kernel.artifact.item.github_repo import GithubRepo
from kernel.artifact.item.pypi_code import PYPICode
from kernel.artifact.item.pypi_wheel import PYPIWheel

# Usable as a field type, e.g. `list[ArtifactSetting]`
# to parse a mixed list of artifacts
ArtifactDef = Annotated[
    Union[
        GithubRepo,
        PYPICode,
        PYPIWheel,
    ],
    Field(discriminator="kind"),
]

_ADAPTER: TypeAdapter = TypeAdapter(ArtifactDef)


class Artifact:
    """
    Entry point for building the concrete artifact class from a description.

    Methods:
    ----------
        from_mapping (BaseArtifact):
            e.g. `Artifact.from_mapping({"kind": "pypi_code", "name": "x", "package": "x"}, path)`;
            `kind` is case-insensitive and picks the class. Raises `ValueError` when
            `kind` is missing or unknown, or when the fields do not fit that class

    """

    @staticmethod
    def from_mapping(
        value: Mapping[str, Any],
        path: str | Path,
    ) -> BaseArtifact:
        _kind: object = value.get("kind")
        if not isinstance(_kind, str):
            _msg: str = f"Missing artifact kind: {_kind!r}"
            raise ValueError(_msg)

        _model: dict = {
            **value,
            "kind": ArtifactKind.from_str(_kind),
            "path": path,
        }
        return _ADAPTER.validate_python(_model)
