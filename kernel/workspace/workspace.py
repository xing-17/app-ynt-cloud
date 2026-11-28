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
        graph (ModuleGraph):
            e.g. `workspace.graph.order(["network"])`; built from `modules` on load,
            so a duplicate code, unknown dependency or cycle fails the whole load

    Args:
    ----------
        root (str | Path | None):
            Raises FileNotFoundError or NotADirectoryError if invalid

    Methods:
    ----------
        get_platform / get_account / get_module (Platform | Account | Module):
            Look up by `name` or `code`, the first match wins; raises
            ValueError if neither is given, NotFoundError (a LookupError) if nothing matches
        overlay (Overlay):
            e.g. `workspace.overlay(platform="ynt", account="prod", module="network")`;
            each argument may be either the name or the code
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
        self.graph: ModuleGraph = ModuleGraph(self.modules)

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

    def _ensure_get_params(
        self,
        name: str | None = None,
        code: str | None = None,
    ) -> None:
        if not name and not code:
            raise ValueError("Either 'name' or 'code' must be provided")

    def get_platform(
        self,
        name: str | None = None,
        code: str | None = None,
    ) -> Platform:
        self._ensure_get_params(name=name, code=code)
        for _platform in self.platforms:
            if name and _platform.name == name:
                return _platform
            if code and _platform.code == code:
                return _platform
        raise NotFoundError("Platform not found")

    def get_account(
        self,
        name: str | None = None,
        code: str | None = None,
    ) -> Account:
        self._ensure_get_params(name=name, code=code)
        for _account in self.accounts:
            if name and _account.name == name:
                return _account
            if code and _account.code == code:
                return _account
        raise NotFoundError("Account not found")

    def get_module(
        self,
        name: str | None = None,
        code: str | None = None,
    ) -> Module:
        self._ensure_get_params(name=name, code=code)
        for _module in self.modules:
            if name and _module.name == name:
                return _module
            if code and _module.code == code:
                return _module
        raise NotFoundError("Module not found")

    def overlay(
        self,
        platform: str,
        account: str,
        module: str,
    ) -> Overlay:
        _platform = self.get_platform(name=platform, code=platform)
        self.stream.info(f"Found platform {_platform.headline}")

        _account = self.get_account(name=account, code=account)
        self.stream.info(f"Found account {_account.headline}")

        _module = self.get_module(name=module, code=module)
        self.stream.info(f"Found module {_module.headline}")

        _result = Overlay(
            platform=_platform,
            account=_account,
            module=_module,
        )
        return _result
