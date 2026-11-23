from __future__ import annotations

from pathlib import Path
from typing import (
    Any,
    ClassVar,
    Mapping,
    Self,
)

import yaml
from jinja2 import (
    Template,
    TemplateError,
)
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    computed_field,
)

from kernel.util.path import IPath

from ._errors import (
    DefinitionError,
    WorkspaceObjectError,
)


class IWorkspaceObject(BaseModel):
    """
    Base class for workspace objects, loaded from a YAML definition.

    Attributes:
    ----------
        kind (str):
            Top-level YAML key under which the object is defined.
        headline (str):
            Human-readable one-line summary, derived from the fields.

    Args:
    ----------
        name (str):
            Object name
        code (str):
            Object code
        alias (str):
            Object alias
        description (str):
            Object description
        tags (Mapping[str, str]):
            Object tags

    Methods:
    ----------
        from_yaml(path: str | Path) -> Self:
            Build an instance from the `kind` section of a YAML file;
            raises DefinitionError if invalid.

    """

    # Class attributes
    model_config = ConfigDict(
        extra="allow",
    )
    kind: ClassVar[str] = "base"

    # Instance attributes
    name: str = Field(
        ...,
        description="The name of the workspace object",
        min_length=1,
    )
    code: str = Field(
        ...,
        description="The code of the workspace object",
        min_length=1,
    )
    alias: str = Field(
        default="",
        description="The alias of the workspace object",
    )
    description: str = Field(
        default="",
        description="The description of the workspace object",
    )
    resources: Mapping[str, Any] = Field(
        default_factory=dict,
        description="The resources of the workspace object",
    )
    tags: Mapping[str, str] = Field(
        default_factory=dict,
        description="The tags of the workspace object",
    )

    _source: Path = PrivateAttr(default=None)

    @computed_field
    @property
    def headline(self) -> str:
        return f"{self.name}"

    @classmethod
    def from_yaml(
        cls,
        path: str | Path,
    ) -> Self:
        path: Path = IPath.resolve(path)

        # Read and parse the YAML file
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw: str = f.read()
                data = yaml.safe_load(raw)
                # First pass is the render context;
                # only dicts can be rendered
                if isinstance(data, dict):
                    data = yaml.safe_load(Template(raw).render(**data))

        except yaml.YAMLError as e:
            _msg: str = f"Failed to read YAML file: {e}"
            raise DefinitionError(_msg)
        except FileNotFoundError as e:
            _msg: str = f"YAML not found: {e}"
            raise DefinitionError(_msg)
        except Exception as e:
            _msg: str = f"Unexpected error: {e}"
            raise WorkspaceObjectError(_msg)
        except TemplateError as e:
            _msg: str = f"Template rendering error: {e}"
            raise WorkspaceObjectError(_msg)

        if not isinstance(data, dict):
            _msg: str = "Workspace object must be dictionary at top level"
            raise DefinitionError(_msg)
        if not isinstance(data.get(cls.kind), dict):
            _msg: str = f"Workspace object must has key '{cls.kind}'"
            raise DefinitionError(_msg)

        # Validate and construct the workspace instance from the YAML data
        try:
            _content = data[cls.kind]
            _workspace: Self = cls.model_validate(_content)
            _workspace._source = path  # Set the private attribute
        except ValidationError as e:
            _msg: str = f"Workspace object validation error: {e}"
            raise DefinitionError(_msg) from e

        return _workspace

    def to_mapping(self) -> dict:
        return self.model_dump(
            mode="json",
            exclude={"headline"},
        )

    @property
    def source(self) -> Path:
        return self._source
