from __future__ import annotations

from typing import Any, Mapping

from omegaconf import DictConfig, OmegaConf

from kernel.domain import Account, Module, Platform, Provider
from kernel.package import PackageStore
from kernel.util.environ import IEnviron


class ModuleContext:
    """
    Context of one module deployed onto one account of one platform.

    `resources` and `tags` are merged in the order platform, account, module;
    later layers win and nested mappings are merged deeply.

    Attributes:
    ----------
        platform (Platform):
            e.g. `context.platform.code`
        account (Account):
            e.g. `context.account.name`
        module (Module):
            e.g. `context.module.name`
        provider (Provider):
            Cloud provider of `account`
        account_id (str):
            `platform.account` when set, else the account id of `account`; lets one
            account host several platforms (environments)
        region (str):
            `platform.region` when set, else the region of `account`
        packages (PackageStore):
            Store of fetched packages, e.g. `context.packages.resolve("pypi_code/demo")`;
            raises RuntimeError when the context was built without one
        project (str):
            Pulumi project name, which is `module.project` (`module.code` unless set);
            several modules may share one project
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
        packages (PackageStore | None):
            Package store shared with the workspace, default is None

    Methods:
    ----------
        to_mapping (dict):
            Plain dict of codes, ids, stack, resources and tags
        qualified_stack (str):
            e.g. `context.qualified_stack("organization")`; the fully qualified
            `<organization>/<project>/<stack>` that a stack reference needs. The
            organization belongs to the backend, so it is passed in
        inject (None):
            e.g. `context.inject(overwrite=False)`; writes `dotenv` into the whole
            process environment via `IEnviron`, overriding existing variables by default

    """

    def __init__(
        self,
        platform: Platform,
        account: Account,
        module: Module,
        packages: PackageStore | None = None,
    ):
        # Keep track of the deployment context stack
        self.platform: Platform = platform
        self.account: Account = account
        self.module: Module = module
        self._packages: PackageStore | None = packages

        # Keep track of the deployment context identifiers
        self.provider: Provider = self.account.provider
        self.account_id: str = self.platform.account or self.account.account
        self.region: str = self.platform.region or self.account.region
        self.project: str = self.module.project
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
    def packages(self) -> PackageStore:
        if self._packages is None:
            raise RuntimeError("ModuleContext was built without a package store")
        return self._packages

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
    ) -> Any:
        # `keys` is a path, e.g. ["vpc", "main"] -> resources["vpc"]["main"]; a missing key raises.
        _node: Any = self.resources
        for _key in keys or []:
            _node = _node[_key]
        if isinstance(_node, DictConfig):
            return OmegaConf.to_container(_node, resolve=True)
        return _node

    def get_tags(
        self,
        extra: dict[str, str] | None = None,
    ) -> dict:
        _tags = OmegaConf.to_container(self.tags)
        _extra = extra or {}
        return {
            **_tags,
            **_extra,
        }
