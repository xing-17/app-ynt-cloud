from __future__ import annotations

from typing import Any, ClassVar, Mapping, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from ._key import PackageItemKey, PackageItemNameField
from ._kind import PackageItemKind


class BasePackageItem(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )
    metafile: ClassVar[str] = ".metafile.json"
    dirname: ClassVar[str] = ".package"

    name: PackageItemNameField = Field(
        ...,
        description="The name of the package item",
    )

    kind: PackageItemKind = Field(
        ...,
        description="The kind of the package item",
    )

    # A validator, not an Annotated type, so subclasses narrowing `kind` to a Literal keep it
    @field_validator("kind", mode="before")
    @classmethod
    def _ensure_kind(cls, value):
        _kind = PackageItemKind.from_string(value)
        return _kind

    @property
    def key(self) -> PackageItemKey:
        return PackageItemKey(
            name=self.name,
            kind=self.kind,
        )

    @classmethod
    def from_mapping(
        cls,
        data: Mapping[str, Any],
    ) -> Self:
        return cls.model_validate(data)
