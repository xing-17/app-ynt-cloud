from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from pydantic import Field

from ._common import IDomainObject


class Module(IDomainObject):
    """
    Module domain object, defined under the `module` YAML key.

    Attributes:
    ----------
        headline (str):
            `<name>`, inherited from IDomainObject.
        path (Path):
            Directory holding `module.yml`
        endpoint (Path):
            `<path>/module.py`

    Args:
    ----------
        name (str):
            Module name
        code (str):
            Module code
        alias (str):
            Module alias
        description (str):
            Module description
        resources (Mapping[str, Any]):
            Module resources
        tags (Mapping[str, str]):
            Module tags
        depends_on (list[str]):
            Names or codes of modules to deploy before this one; resolved and
            ordered by `Workspace.resolve_order`

    """

    kind: ClassVar[str] = "module"

    # [Inherited] name: str
    # [Inherited] code: str
    # [Inherited] alias: str
    # [Inherited] description: str
    # [Inherited] tags: Mapping[str, str]
    depends_on: list[str] = Field(
        default_factory=list,
        description="Modules that must be deployed before this one",
    )

    @property
    def path(self) -> Path:
        return self.source.parent

    @property
    def endpoint(self) -> Path:
        return self.path / "module.py"
