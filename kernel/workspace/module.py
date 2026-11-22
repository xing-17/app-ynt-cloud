from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from ._common import IWorkspaceObject


class Module(IWorkspaceObject):
    """
    Module workspace object, defined under the `module` YAML key.

    Attributes:
    ----------
        headline (str):
            `<name>`, inherited from IWorkspaceObject.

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
        tags (Mapping[str, str]):
            Module tags

    """

    kind: ClassVar[str] = "module"

    # [Inherited] name: str
    # [Inherited] code: str
    # [Inherited] alias: str
    # [Inherited] description: str
    # [Inherited] tags: Mapping[str, str]

    @property
    def path(self) -> Path:
        return self.source.parent

    @property
    def endpoint(self) -> Path:
        return self.path / "module.py"
