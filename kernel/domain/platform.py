from __future__ import annotations

from typing import ClassVar

from pydantic import (
    Field,
    computed_field,
)

from ._common import IDomainObject


class Platform(IDomainObject):
    """
    Platform domain object, defined under the `platform` YAML key.

    Attributes:
    ----------
        headline (str):
            `<name>` (`<code>` when name is None), with ` (<alias>)` appended when alias is set.

    Args:
    ----------
        code (str):
            Platform code
        name (str | None):
            Platform display name, default is None
        account (str | None):
            Platform account, default is None
        region (str | None):
            Platform region, default is None
        alias (str):
            Platform alias
        description (str):
            Platform description
        resources (Mapping[str, Any]):
            Platform resources
        tags (Mapping[str, str]):
            Platform tags

    """

    kind: ClassVar[str] = "platform"

    # [Inherited] name: str
    # [Inherited] code: str
    # [Inherited] alias: str
    # [Inherited] description: str
    # [Inherited] tags: Mapping[str, str]
    account: str | None = Field(
        default=None,
        description="[Optional] The account of the platform",
    )
    region: str | None = Field(
        default=None,
        description="[Optional] The region of the platform",
    )

    @computed_field
    @property
    def headline(self) -> str:
        _headline: str = self.name or self.code
        if self.alias:
            _headline += f" ({self.alias})"
        return _headline
