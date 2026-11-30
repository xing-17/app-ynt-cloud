from __future__ import annotations

from typing import Any, ClassVar, Mapping

from pydantic import (
    Field,
    computed_field,
)

from ._common import IDomainObject
from .provider import Provider


class Account(IDomainObject):
    """
    Cloud account domain object, defined under the `account` YAML key.

    Attributes:
    ----------
        headline (str):
            `<account> <code>`, with ` (<alias>)` appended when alias is set.

    Args:
    ----------
        code (str):
            Account code
        name (str | None):
            Account display name, default is None
        provider (Provider):
            Cloud provider, e.g. `alicloud` or `aws`
        account (str):
            Account ID
        region (str):
            Account region
        bootstrap (Mapping[str, Any]):
            Account-level bootstrap parameters read by `kernel.bootstrap`, default is empty;
            e.g. `state_bucket` overrides the generated Pulumi state bucket name
        alias (str):
            Account alias
        description (str):
            Account description
        resources (Mapping[str, Any]):
            Account resources
        tags (Mapping[str, str]):
            Account tags

    """

    kind: ClassVar[str] = "account"

    # [Inherited] name: str
    # [Inherited] code: str
    # [Inherited] alias: str
    # [Inherited] description: str
    # [Inherited] tags: Mapping[str, str]
    provider: Provider = Field(
        ...,
        description="[Required] The cloud provider of the account",
    )
    account: str = Field(
        ...,
        description="[Required] The account ID of the account",
    )
    region: str = Field(
        ...,
        description="[Required] The region of the account",
    )
    bootstrap: Mapping[str, Any] = Field(
        default_factory=dict,
        description="[Optional] Account-level bootstrap parameters",
    )

    @computed_field
    @property
    def headline(self) -> str:
        _headline: str = f"{self.account} {self.code}"
        if self.alias:
            _headline += f" ({self.alias})"
        return _headline
