from __future__ import annotations

from typing import Mapping

from omegaconf import DictConfig, OmegaConf

from kernel.workspace.account import Account
from kernel.workspace.module import Module
from kernel.workspace.platform import Platform


class DeployContext:
    """
    Deployment context: one module deployed onto one account of one platform.

    `resources` and `tags` are overlaid in the order platform < account < module,
    so the more specific object wins; nested resource mappings are merged deeply.

    Attributes:
    ----------
        platform (Platform):
            e.g. `context.platform.code`
        account (Account):
            e.g. `context.account.name`
        module (Module):
            e.g. `context.module.name`
        resources (DictConfig):
            Merged and read-only; supports both `resources["bucket"]`
            and `resources.bucket`
        tags (DictConfig):
            Merged tags

    """

    def __init__(
        self,
        platform: Platform,
        account: Account,
        module: Module,
    ):
        # Keep track of the deployment context stack
        self.platform: Platform = platform
        self.account: Account = account
        self.module: Module = module

        # Keep track of the deployment context identifiers
        self.account_id: str = self.account.account
        self.region: str = self.account.region
        self.stack: str = self._resolve_stack()
        self.resources: DictConfig = self._overlay_resources()
        self.tags: DictConfig = self._overlay_tags()

    def _resolve_stack(self) -> str:
        _pcode: str = self.platform.code
        _acode: str = self.account.code
        _mcode: str = self.module.code
        return f"{_pcode}-{_acode}-{_mcode}"

    def _overlay_resources(self) -> DictConfig:
        _layers: list[Mapping] = [
            self.platform.resources,
            self.account.resources,
            self.module.resources,
        ]
        return self._overlay(_layers)

    def _overlay_tags(self) -> DictConfig:
        _layers: list[Mapping] = [
            self.platform.tags,
            self.account.tags,
            self.module.tags,
        ]
        return self._overlay(_layers)

    def _overlay(
        self,
        layers: list[Mapping],
    ) -> DictConfig:
        _all: list[DictConfig] = []
        for layer in layers:
            _item: DictConfig = OmegaConf.create(dict(layer))
            _all.append(_item)
        _merged: DictConfig = OmegaConf.merge(*_all)
        OmegaConf.set_readonly(_merged, True)
        return _merged

    def _resolve_keys(
        self,
        keys: str | list[str] | None = None,
    ) -> list[str]:
        if keys is None:
            return []
        if isinstance(keys, str):
            return [keys]
        return keys

    def to_mapping(self) -> dict:
        return {
            "platform": self.platform.code,
            "account": self.account.code,
            "module": self.module.code,
            "account_id": self.account_id,
            "region": self.region,
            "stack": self.stack,
            "resources": OmegaConf.to_container(self.resources),
            "tags": OmegaConf.to_container(self.tags),
        }
