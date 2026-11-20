from __future__ import annotations

from pathlib import Path
import yaml
from typing import (
    ClassVar,
    Mapping,
    Self,
)
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    model_validator,
)

from ._errors import (
    WorkspaceError,
    DefinitionError,
)


class IWorkspace(BaseModel):
    # Class attributes
    model_config = ConfigDict(
        frozen=True,
        extra="allow",
    )
    kind: ClassVar[str] = "base"

    # Instance attributes
    name: str = Field(
        ...,
        description="The name of the workspace",
        min_length=1,
    )
    code: str = Field(
        ...,
        description="The code of the workspace",
        min_length=1,
    )
    alias: str = Field(
        default="",
        description="The alias of the workspace",
    )
    description: str = Field(
        default="",
        description="The description of the workspace",
    )
    tags: Mapping[str, str] = Field(
        default_factory=dict,
        description="The tags of the workspace",
    )

    # Private instance attributes
    _headline: str = PrivateAttr(default="")

    @model_validator(mode="after")
    def derive_headline(self) -> Self:
        _headline: str = f"{self.name}"
        object.__setattr__(self, "_headline", _headline)
        return self

    @classmethod
    def from_yaml(
        cls,
        path: str | Path,
    ) -> Self:
        path: Path = Path(path).expanduser().resolve()

        # Read and parse the YAML file
        try:
            with open(path, "r") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            _msg: str = f"Failed to read YAML file: {e}"
            raise DefinitionError(_msg, path)
        except FileNotFoundError as e:
            _msg: str = f"YAML not found: {e}"
            raise DefinitionError(_msg, path)
        except Exception as e:
            _msg: str = f"Unexpected error: {e}"
            raise WorkspaceError(_msg, path)
        if not isinstance(data, dict):
            _msg: str = f"Workspace must be dictionary at top level"
            raise DefinitionError(_msg, path)
        if not isinstance(data.get(cls.kind), dict):
            _msg: str = f"Workspace must has key '{cls.kind}'"
            raise DefinitionError(_msg, path)

        # Validate and construct the workspace instance from the YAML data
        try:
            _content = data[cls.kind]
            _workspace: Self = cls.model_validate(_content)
        except ValidationError as e:
            _msg: str = f"Workspace validation error: {e}"
            raise DefinitionError(_msg, path) from e

        return _workspace
