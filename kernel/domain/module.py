from __future__ import annotations

from pathlib import Path
from typing import ClassVar, Self

from pydantic import Field, model_validator

from ._common import IDomainObject


class Module(IDomainObject):
    """
    Module domain object, defined under the `module` YAML key.

    Attributes:
    ----------
        headline (str):
            `<name>` or `<code>` when name is None, inherited from IDomainObject.
        path (Path):
            Directory holding `module.yml`
        endpoint (Path):
            `<path>/module.py`

    Args:
    ----------
        code (str):
            Module code
        name (str | None):
            Module display name, default is None
        alias (str):
            Module alias
        description (str):
            Module description
        resources (Mapping[str, Any]):
            Module resources
        tags (Mapping[str, str]):
            Module tags
        project (str | None):
            Pulumi project the module belongs to; several modules may share one,
            and `code` is used when not set
        depends_on (list[str]):
            Codes of modules to deploy before this one; resolved and
            ordered by `ModuleGraph`

    """

    kind: ClassVar[str] = "module"

    # [Inherited] name: str
    # [Inherited] code: str
    # [Inherited] alias: str
    # [Inherited] description: str
    # [Inherited] tags: Mapping[str, str]
    project: str | None = Field(
        default=None,
        description="Project this module belongs to, derived from code if not set",
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="Modules that must be deployed before this one",
    )

    @model_validator(mode="after")
    def derive_project(self) -> Self:
        if self.project is None:
            object.__setattr__(self, "project", self.code)
        return self

    @property
    def path(self) -> Path:
        return self.source.parent

    @property
    def endpoint(self) -> Path:
        return self.path / "module.py"
