from __future__ import annotations

from typing import Any, Mapping

from kernel.domain import Account, Platform, Provider


class BootstrapContext:
    """
    Context of bootstrapping one account for one platform; the module-less
    counterpart of `ModuleContext`.

    Attributes:
    ----------
        platform (Platform):
            e.g. `context.platform.code`
        account (Account):
            e.g. `context.account.code`
        provider (Provider):
            Cloud provider of `account`
        account_id (str):
            `platform.account` when set, else the account id of `account`
        region (str):
            `platform.region` when set, else the region of `account`
        bootstrap (Mapping[str, Any]):
            Copy of `account.bootstrap`
        state_bucket (str):
            `<platform.code>-<account.code>-pulumi-state` unless `bootstrap["state_bucket"]` is set
        tags (dict[str, str]):
            Platform tags overridden by account tags
        dotenv (dict[str, str]):
            Platform dotenv overridden by account dotenv; a fresh copy on each access.
            Not part of `to_mapping`, since it may hold secrets

    Args:
    ----------
        platform (Platform), account (Account):
            Source objects, never mutated

    Methods:
    ----------
        to_mapping (dict):
            Plain dict of codes, ids, bucket name and tags

    Supported keys:
    ----------
        state_bucket (str):
            Name of the state bucket used for storing Pulumi state files.

    """

    def __init__(
        self,
        platform: Platform,
        account: Account,
    ):
        self.platform: Platform = platform
        self.account: Account = account
        self.provider: Provider = account.provider
        self.account_id: str = platform.account or account.account
        self.region: str = platform.region or account.region
        self.bootstrap: Mapping[str, Any] = dict(account.bootstrap)
        self.state_bucket: str = self._resolve_state_bucket()
        self.tags: dict[str, str] = {
            **platform.tags,
            **account.tags,
        }
        self._dotenv: dict[str, str] = {
            **platform.dotenv,
            **account.dotenv,
        }

    def _resolve_state_bucket(self) -> str:
        _override: Any = self.bootstrap.get("state_bucket")
        if _override:
            return str(_override)
        return f"{self.platform.code}-{self.account.code}-pulumi-state"

    @property
    def dotenv(self) -> dict[str, str]:
        return dict(self._dotenv)

    def to_mapping(self) -> dict:
        return {
            "platform": self.platform.code,
            "account": self.account.code,
            "account_id": self.account_id,
            "region": self.region,
            "state_bucket": self.state_bucket,
            "tags": dict(self.tags),
        }
