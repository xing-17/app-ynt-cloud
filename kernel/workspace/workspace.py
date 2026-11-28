from __future__ import annotations

from pathlib import Path
from typing import ClassVar, Iterator, TypeVar

from xlogging import (
    ColorConsoleGroup,
    EventStream,
    FileGroup,
)

from kernel.domain import (
    Account,
    IDomainObject,
    Module,
    NotFoundError,
    Platform,
)
from kernel.package.store import PackageStore
from kernel.util.path import IPath
from kernel.workspace.graph import ModuleGraph
from kernel.workspace.overlay import Overlay

# Generic concept set interface for managing collections
C = TypeVar(
    "C",
    bound=IDomainObject,
)


class Workspace:
    """
    Workspace on disk: loads every platform, account and module definition.

    Layout under `root`; `modules` is scanned recursively for `module.yml`,
    `platforms` and `accounts` for top-level `*.yml`; hidden files are skipped.
    `.logs` and `workspace/packages` are created when missing, while the
    `modules`, `accounts` and `platforms` directories must already exist.

    Attributes:
    ----------
        root (Path):
            App root, defaults to the app directory containing `kernel/`
        log_path (Path):
            `<root>/.logs`
        workspace_path (Path):
            `<root>/workspace`
        modules_path (Path):
            `<workspace>/modules`
        accounts_path (Path):
            `<workspace>/accounts`
        platforms_path (Path):
            `<workspace>/platforms`
        packages_path (Path):
            `<workspace>/packages`
        package_store (PackageStore):
            e.g. `workspace.package_store.add({...})`, rooted at `packages_path`
        stream (EventStream):
            Event stream writing to `log_path` and the console
        platforms (list[Platform]):
            e.g. `workspace.platforms[0].code`
        accounts (list[Account]):
            e.g. `workspace.accounts[0].code`
        modules (list[Module]):
            e.g. `workspace.modules[0].code`

    The module dependency graph is built from `modules` on load and kept private,
    so a duplicate code, unknown dependency or cycle fails the whole load.

    Args:
    ----------
        root (str | Path | None):
            Raises FileNotFoundError or NotADirectoryError if invalid

    Methods:
    ----------
        get_platform / get_account / get_module (Platform | Account | Module):
            e.g. `workspace.get_module("net")`; `ref` is a code or a name, code wins;
            raises NotFoundError (a LookupError) if nothing matches
        get_depend_ons (list[Module]):
            e.g. `workspace.get_depend_ons("app", transitive=True)`; what `ref` depends on
        get_depend_bys (list[Module]):
            e.g. `workspace.get_depend_bys("storage")`; what depends on `ref`
        overlay (Overlay):
            e.g. `workspace.overlay(platform="ynt", account="prod", module="network")`;
            each argument is a code or a name, code wins
    """

    default_root: ClassVar[Path] = Path(__file__).resolve().parents[2]

    def __init__(
        self,
        root: str | Path | None = None,
    ):
        self.root: Path = self._resolve_root(root)
        self.log_path: Path = self._resolve_path(
            path=self.root / ".logs",
            ensure=True,
        )
        self.stream: EventStream = EventStream.from_options(
            name="workspace",
            level="INFO",
            handlers=[
                FileGroup(
                    name="workspace",
                    path=self.log_path,
                ),
                ColorConsoleGroup(),
            ],
        )
        self.workspace_path: Path = self._resolve_path(
            path=self.root / "workspace",
            ensure=True,
        )
        self.modules_path: Path = self._resolve_path(
            path=self.workspace_path / "modules",
            check=True,
        )
        self.accounts_path: Path = self._resolve_path(
            path=self.workspace_path / "accounts",
            check=True,
        )
        self.platforms_path: Path = self._resolve_path(
            path=self.workspace_path / "platforms",
            check=True,
        )
        self.packages_path: Path = self._resolve_path(
            path=self.workspace_path / "packages",
            ensure=True,
        )
        self.package_store: PackageStore = PackageStore(self.packages_path)
        self.platforms: list[Platform] = self._resolve_platforms()
        self.accounts: list[Account] = self._resolve_accounts()
        self.modules: list[Module] = self._resolve_modules()
        self._graph: ModuleGraph = ModuleGraph(self.modules)

    def _resolve_root(
        self,
        path: str | Path | None = None,
    ) -> Path:
        if not path:
            path = self.default_root
        _path: Path = IPath.resolve(path)
        if not _path.exists():
            raise FileNotFoundError(f"Path not found: {_path}")
        if not _path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {_path}")
        return _path

    def _resolve_path(
        self,
        path: str | Path,
        check: bool = False,
        ensure: bool = False,
    ) -> Path:
        # Not `IPath.resolve_dir(check=True)`: it cannot tell a file from a missing path
        _path: Path = IPath.resolve(path)
        if check and not _path.exists():
            raise FileNotFoundError(f"Path not found: {_path}")
        if check and not _path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {_path}")
        if ensure:
            IPath.resolve_dir(_path, ensure=True)
        return _path

    def _resolve_platforms(self) -> list[Platform]:
        _platforms: list[Platform] = []
        for _file in self._list_files(
            path=self.platforms_path,
            patterns=["*.yml"],
            recursive=False,
        ):
            _platform: Platform = Platform.from_yaml(_file)
            _platforms.append(_platform)
        return _platforms

    def _resolve_accounts(self) -> list[Account]:
        _accounts: list[Account] = []
        for _file in self._list_files(
            path=self.accounts_path,
            patterns=["*.yml"],
            recursive=False,
        ):
            _account: Account = Account.from_yaml(_file)
            _accounts.append(_account)
        return _accounts

    def _resolve_modules(self) -> list[Module]:
        _modules: list[Module] = []
        for _file in self._list_files(
            path=self.modules_path,
            patterns=["**/module.yml"],
            recursive=True,
        ):
            _module: Module = Module.from_yaml(_file)
            _modules.append(_module)
        return _modules

    def _list_files(
        self,
        path: Path,
        patterns: list[str],
        recursive: bool = False,
    ) -> list[Path]:
        _files: set[Path] = set()
        for _ptrn in patterns:
            if recursive:
                _itr: Iterator[Path] = path.rglob(_ptrn)
            else:
                _itr: Iterator[Path] = path.glob(_ptrn)

            for _file in _itr:
                if _file.is_file() and not _file.name.startswith("."):
                    _files.update({_file})
        return list(_files)

    def _find(
        self,
        items: list[C],
        ref: str,
        label: str,
    ) -> C:
        # Code wins over name, so a name can never shadow another object's code
        for _item in items:
            if _item.code == ref:
                return _item
        for _item in items:
            if _item.name == ref:
                return _item
        raise NotFoundError(f"{label} not found: '{ref}'")

    def get_platform(
        self,
        ref: str,
    ) -> Platform:
        return self._find(
            items=self.platforms,
            ref=ref,
            label="Platform",
        )

    def get_account(
        self,
        ref: str,
    ) -> Account:
        return self._find(
            items=self.accounts,
            ref=ref,
            label="Account",
        )

    def get_module(
        self,
        ref: str,
    ) -> Module:
        return self._find(
            items=self.modules,
            ref=ref,
            label="Module",
        )

    def get_depend_ons(
        self,
        ref: str,
        transitive: bool = False,
    ) -> list[Module]:
        return self._graph.depend_on(
            ref=ref,
            transitive=transitive,
        )

    def get_depend_bys(
        self,
        ref: str,
        transitive: bool = False,
    ) -> list[Module]:
        return self._graph.depend_by(
            ref=ref,
            transitive=transitive,
        )

    def overlay(
        self,
        platform: str,
        account: str,
        module: str,
    ) -> Overlay:
        _platform = self.get_platform(platform)
        self.stream.info(f"Found platform {_platform.headline}")

        _account = self.get_account(account)
        self.stream.info(f"Found account {_account.headline}")

        _module = self.get_module(module)
        self.stream.info(f"Found module {_module.headline}")

        _result = Overlay(
            platform=_platform,
            account=_account,
            module=_module,
        )
        return _result
