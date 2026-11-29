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
    StrictUndefined,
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

from kernel.util.dotenv import IDotenv
from kernel.util.path import IPath

from ._errors import (
    DefinitionError,
    DomainObjectError,
)


class IDomainObject(BaseModel):
    """
    Base class for domain objects, loaded from a YAML definition.

    Attributes:
    ----------
        kind (str):
            Top-level YAML key under which the object is defined.
        headline (str):
            Human-readable one-line summary, `name` or `code` when name is None.
        source (Path):
            YAML file the object was loaded from; set by `from_yaml`.
        dotenv_path (Path | None):
            Fixed `<source dir>/<source stem>.env`, e.g. `accounts/prod.env`;
            None when there is no source.
        dotenv (dict[str, str]):
            Values read from `dotenv_path` by `from_yaml`; empty if the file is
            missing. Kept out of `to_mapping` since it may hold secrets.

    Args:
    ----------
        code (str):
            Object code, the identifier used for lookup and naming
        name (str | None):
            Display name only, default is None
        alias (str):
            Object alias
        description (str):
            Object description
        resources (Mapping[str, Any]):
            Object resources
        tags (Mapping[str, str]):
            Object tags

    Methods:
    ----------
        from_yaml (Self):
            Build an instance from the `kind` section of a YAML file, which is first
            rendered as a Jinja template against its own top-level keys, e.g.
            `"{{ module.code }}-x"`; an undefined name is an error, not an empty string.
            Raises DefinitionError if the file is missing or malformed, the template
            fails to render, the content is invalid or the dotenv file is unreadable;
            any other failure raises DomainObjectError.
        to_mapping (dict):
            JSON-compatible dump without `headline`.

    """

    # Class attributes
    model_config = ConfigDict(
        extra="forbid",
    )
    kind: ClassVar[str] = "base"

    # Instance attributes
    code: str = Field(
        ...,
        description="The code of the domain object",
        min_length=1,
    )
    name: str | None = Field(
        default=None,
        description="The display name of the domain object",
    )
    alias: str = Field(
        default="",
        description="The alias of the domain object",
    )
    description: str = Field(
        default="",
        description="The description of the domain object",
    )
    resources: Mapping[str, Any] = Field(
        default_factory=dict,
        description="The resources of the domain object",
    )
    tags: Mapping[str, str] = Field(
        default_factory=dict,
        description="The tags of the domain object",
    )

    _source: Path = PrivateAttr(default=None)
    _dotenv: dict[str, str] = PrivateAttr(default_factory=dict)

    @computed_field
    @property
    def headline(self) -> str:
        return self.name or self.code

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
                    _template = Template(raw, undefined=StrictUndefined)
                    data = yaml.safe_load(_template.render(**data))

        except yaml.YAMLError as e:
            _msg: str = f"Failed to read YAML file: {e}"
            raise DefinitionError(_msg)
        except FileNotFoundError as e:
            _msg: str = f"YAML not found: {e}"
            raise DefinitionError(_msg)
        except TemplateError as e:
            _msg: str = f"Template rendering error: {e}"
            raise DefinitionError(_msg) from e
        except Exception as e:
            _msg: str = f"Unexpected error: {e}"
            raise DomainObjectError(_msg)

        if not isinstance(data, dict):
            _msg: str = "Domain object must be dictionary at top level"
            raise DefinitionError(_msg)
        if not isinstance(data.get(cls.kind), dict):
            _msg: str = f"Domain object must has key '{cls.kind}'"
            raise DefinitionError(_msg)

        # Validate and construct the domain instance from the YAML data
        try:
            _content = data[cls.kind]
            _domain: Self = cls.model_validate(_content)
            _domain._source = path  # Set the private attribute
            _domain._dotenv = IDotenv.read(_domain.dotenv_path)
        except ValidationError as e:
            _msg: str = f"Domain object validation error: {e}"
            raise DefinitionError(_msg) from e
        except OSError as e:
            _msg: str = f"Failed to read dotenv file: {e}"
            raise DefinitionError(_msg) from e

        return _domain

    def to_mapping(self) -> dict:
        return self.model_dump(
            mode="json",
            exclude={"headline"},
        )

    @property
    def source(self) -> Path:
        return self._source

    @property
    def dotenv_path(self) -> Path | None:
        if self._source is None:
            return None
        return self._source.with_suffix(".env")

    @property
    def dotenv(self) -> dict[str, str]:
        return dict(self._dotenv)
