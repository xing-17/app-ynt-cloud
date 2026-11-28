from __future__ import annotations

from typing import Any, Mapping

from omegaconf import DictConfig, OmegaConf

from kernel.domain import Account, Module, Platform, Provider
from kernel.util.environ import IEnviron


class Overlay:
    """
    Overlay of one module deployed onto one account of one platform.

    `resources` and `tags` are merged in the order platform, account, module;
    later layers win and nested mappings are merged deeply.

    Attributes:
    ----------
        platform (Platform):
            e.g. `overlay.platform.code`
        account (Account):
            e.g. `overlay.account.name`
        module (Module):
            e.g. `overlay.module.name`
        provider (Provider):
            Cloud provider of `account`
        account_id (str):
            Account id of `account`
        region (str):
            Region of `account`
        project (str):
            Pulumi project name, which is `module.code`
        stack (str):
            `<platform.code>-<account.code>-<module.code>-stack`
        resources (DictConfig):
            Merged and read-only; supports both `resources["bucket"]`
            and `resources.bucket`; a missing key raises
        tags (DictConfig):
            Merged and read-only tags
        dotenv (dict[str, str]):
            Dotenv values merged in the same order; a fresh copy on each access.
            Not part of `to_mapping`, since it may hold secrets

    Args:
    ----------
        platform (Platform), account (Account), module (Module):
            Source objects, never mutated

    Methods:
    ----------
        to_mapping (dict):
            Plain dict of codes, ids, stack, resources and tags
        qualified_stack (str):
            e.g. `overlay.qualified_stack("organization")`; the fully qualified
            `<organization>/<project>/<stack>` that a stack reference needs. The
            organization belongs to the backend, so it is passed in
        inject (None):
            e.g. `overlay.inject(overwrite=False)`; writes `dotenv` into the whole
            process environment via `IEnviron`, overriding existing variables by default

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
        self.provider: Provider = self.account.provider
        self.account_id: str = self.account.account
        self.region: str = self.account.region
        self.project: str = self.module.code
        self.stack: str = self._resolve_stack()
        self.resources: DictConfig = self._overlay_resources()
        self.tags: DictConfig = self._overlay_tags()
        self._dotenv: dict[str, str] = self._overlay_dotenv()

    def _resolve_stack(self) -> str:
        _pcode: str = self.platform.code
        _acode: str = self.account.code
        _mcode: str = self.module.code
        return f"{_pcode}-{_acode}-{_mcode}-stack"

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

    def _overlay_dotenv(self) -> dict[str, str]:
        _merged: dict[str, str] = {}
        for _obj in (
            self.platform,
            self.account,
            self.module,
        ):
            _merged.update(_obj.dotenv)
        return _merged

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

    def qualified_stack(
        self,
        organization: str | None = None,
    ) -> str:
        if not organization:
            organization = "organization"
        return f"{organization}/{self.project}/{self.stack}"

    @property
    def dotenv(self) -> dict[str, str]:
        return dict(self._dotenv)

    def inject(
        self,
        overwrite: bool = True,
    ) -> None:
        for _key, _value in self._dotenv.items():
            IEnviron.set(
                _key,
                _value,
                overwrite=overwrite,
            )

    def get_resources(
        self,
        keys: list[str] | None = None,
    ) -> dict[str, Any]:
        _node: DictConfig = self.resources
        if keys is not None:
            _node = OmegaConf.create({k: self.resources[k] for k in keys})  # missing key raises
        return OmegaConf.to_container(_node, resolve=True)

    def get_tags(self) -> dict:
        return OmegaConf.to_container(self.tags)
