from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from kernel.domain import (
    Account,
    DefinitionError,
    DependencyCycleError,
    Module,
    NotFoundError,
    Platform,
)
from kernel.workspace import Overlay, Workspace


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _platform_yaml(name: str, code: str) -> str:
    return f"platform:\n  name: {name}\n  code: {code}\n  tags:\n    p: {code}\n"


def _account_yaml(name: str, code: str) -> str:
    return f"account:\n  name: {name}\n  code: {code}\n  account: '1234'\n  region: cn-shanghai\n"


def _module_yaml(name: str, code: str) -> str:
    return f"module:\n  name: {name}\n  code: {code}\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    _write(tmp_path / "workspace/platforms/p.yml", _platform_yaml("plat", "pc"))
    _write(tmp_path / "workspace/accounts/a.yml", _account_yaml("acct", "ac"))
    _write(tmp_path / "workspace/modules/net/module.yml", _module_yaml("network", "net"))
    return tmp_path


@pytest.fixture
def ws(root: Path) -> Workspace:
    return Workspace(root)


class TestWorkspaceRoot:
    def test_default_root_is_app_directory(self):
        assert (Workspace.default_root / "kernel").is_dir()
        assert (Workspace.default_root / "workspace").is_dir()

    def test_missing_root_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            Workspace(tmp_path / "missing")

    def test_file_root_raises(self, tmp_path):
        _file = tmp_path / "a.txt"
        _file.touch()
        with pytest.raises(NotADirectoryError):
            Workspace(_file)

    def test_accepts_str_root(self, root):
        assert Workspace(str(root)).root == root.resolve()


class TestWorkspacePaths:
    def test_resolves_sub_paths(self, ws, root):
        _root = root.resolve()
        assert ws.workspace_path == _root / "workspace"
        assert ws.modules_path == _root / "workspace/modules"
        assert ws.accounts_path == _root / "workspace/accounts"
        assert ws.platforms_path == _root / "workspace/platforms"
        assert ws.packages_path == _root / "workspace/packages"
        assert ws.log_path == _root / ".logs"

    def test_creates_packages_and_logs_dirs(self, ws):
        assert ws.packages_path.is_dir()
        assert ws.log_path.is_dir()

    def test_package_store_is_rooted_in_workspace(self, ws):
        assert ws.package_store.path == ws.packages_path

    @pytest.mark.parametrize("missing", ["modules", "accounts", "platforms"])
    def test_missing_required_dir_raises(self, root, missing):
        shutil.rmtree(root / "workspace" / missing)
        with pytest.raises(FileNotFoundError):
            Workspace(root)

    def test_required_dir_that_is_a_file_raises(self, root):
        shutil.rmtree(root / "workspace/accounts")
        (root / "workspace/accounts").touch()
        with pytest.raises(NotADirectoryError):
            Workspace(root)


class TestWorkspaceLoading:
    def test_loads_each_kind(self, ws):
        assert [type(p) for p in ws.platforms] == [Platform]
        assert [type(a) for a in ws.accounts] == [Account]
        assert [type(m) for m in ws.modules] == [Module]
        assert ws.platforms[0].code == "pc"
        assert ws.accounts[0].code == "ac"
        assert ws.modules[0].code == "net"

    def test_loads_multiple_files(self, root):
        _write(root / "workspace/platforms/q.yml", _platform_yaml("plat2", "pc2"))
        ws = Workspace(root)
        assert sorted(p.code for p in ws.platforms) == ["pc", "pc2"]

    def test_modules_are_found_recursively(self, root):
        _write(root / "workspace/modules/a/b/module.yml", _module_yaml("deep", "deep"))
        ws = Workspace(root)
        assert sorted(m.code for m in ws.modules) == ["deep", "net"]

    def test_only_module_yml_is_loaded_as_module(self, root):
        _write(root / "workspace/modules/net/other.yml", _module_yaml("x", "x"))
        assert [m.code for m in Workspace(root).modules] == ["net"]

    def test_platforms_and_accounts_are_not_recursive(self, root):
        _write(root / "workspace/platforms/sub/q.yml", _platform_yaml("n", "nc"))
        _write(root / "workspace/accounts/sub/b.yml", _account_yaml("n", "nc"))
        ws = Workspace(root)
        assert [p.code for p in ws.platforms] == ["pc"]
        assert [a.code for a in ws.accounts] == ["ac"]

    def test_non_yml_files_are_ignored(self, root):
        _write(root / "workspace/platforms/readme.md", "not yaml")
        _write(root / "workspace/platforms/q.yaml", _platform_yaml("n", "nc"))
        assert [p.code for p in Workspace(root).platforms] == ["pc"]

    def test_hidden_files_are_skipped(self, root):
        _write(root / "workspace/platforms/.hidden.yml", _platform_yaml("n", "nc"))
        _write(root / "workspace/modules/x/.module.yml", _module_yaml("x", "x"))
        ws = Workspace(root)
        assert [p.code for p in ws.platforms] == ["pc"]
        assert [m.code for m in ws.modules] == ["net"]

    def test_empty_workspace_loads_nothing(self, tmp_path):
        for _kind in ("platforms", "accounts", "modules"):
            (tmp_path / "workspace" / _kind).mkdir(parents=True)
        ws = Workspace(tmp_path)
        assert (ws.platforms, ws.accounts, ws.modules) == ([], [], [])

    def test_invalid_definition_propagates(self, root):
        _write(root / "workspace/platforms/bad.yml", "not: a platform\n")
        with pytest.raises(DefinitionError):
            Workspace(root)


class TestWorkspaceGet:
    @pytest.mark.parametrize(
        "method, name, code",
        [
            ("get_platform", "plat", "pc"),
            ("get_account", "acct", "ac"),
            ("get_module", "network", "net"),
        ],
    )
    def test_finds_by_code_or_name(self, ws, method, name, code):
        _get = getattr(ws, method)
        assert _get(code).name == name
        assert _get(name).code == code

    @pytest.mark.parametrize(
        "method, message",
        [
            ("get_platform", "Platform not found: 'nope'"),
            ("get_account", "Account not found: 'nope'"),
            ("get_module", "Module not found: 'nope'"),
        ],
    )
    def test_unknown_raises_lookup_error(self, ws, method, message):
        with pytest.raises(LookupError, match=message):
            getattr(ws, method)("nope")

    def test_code_wins_over_name(self, root):
        _write(root / "workspace/modules/x/module.yml", _module_yaml("net", "x"))
        ws = Workspace(root)
        assert ws.get_module("net").code == "net"


class TestWorkspaceOverlay:
    def test_returns_overlay(self, ws):
        result = ws.overlay(platform="pc", account="ac", module="net")
        assert isinstance(result, Overlay)
        assert result.stack == "pc-ac-net-stack"
        assert result.tags == {"p": "pc"}

    def test_accepts_names_and_codes(self, ws):
        result = ws.overlay(platform="plat", account="acct", module="network")
        assert result.stack == "pc-ac-net-stack"

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"platform": "x", "account": "ac", "module": "net"},
            {"platform": "pc", "account": "x", "module": "net"},
            {"platform": "pc", "account": "ac", "module": "x"},
        ],
    )
    def test_unknown_object_raises(self, ws, kwargs):
        with pytest.raises(LookupError):
            ws.overlay(**kwargs)


def _module_with_deps(root: Path, code: str, depends_on: list[str]) -> None:
    _deps = "".join(f"\n    - {_d}" for _d in depends_on)
    _text = f"module:\n  name: {code}\n  code: {code}\n  depends_on:{_deps or ' []'}\n"
    _write(root / f"workspace/modules/{code}/module.yml", _text)


class TestWorkspaceDependencies:
    @pytest.fixture
    def chain(self, root) -> Workspace:
        _module_with_deps(root, "storage", [])
        _module_with_deps(root, "gateway", ["storage"])
        _module_with_deps(root, "app", ["gateway"])
        return Workspace(root)

    def test_get_depend_ons(self, chain):
        assert [_m.code for _m in chain.get_depend_ons("app")] == ["gateway"]
        assert [_m.code for _m in chain.get_depend_ons("app", transitive=True)] == [
            "storage",
            "gateway",
        ]

    def test_get_depend_bys(self, chain):
        assert [_m.code for _m in chain.get_depend_bys("storage")] == ["gateway"]
        assert [_m.code for _m in chain.get_depend_bys("storage", transitive=True)] == [
            "gateway",
            "app",
        ]

    def test_accepts_name_as_ref(self, root):
        _write(root / "workspace/modules/a/module.yml", _module_yaml("alpha", "a"))
        _write(
            root / "workspace/modules/b/module.yml",
            "module:\n  name: beta\n  code: b\n  depends_on:\n    - a\n",
        )
        ws = Workspace(root)
        assert [_m.code for _m in ws.get_depend_ons("beta")] == ["a"]
        assert [_m.code for _m in ws.get_depend_bys("alpha")] == ["b"]

    def test_unknown_ref_raises(self, ws):
        with pytest.raises(NotFoundError):
            ws.get_depend_ons("nope")
        with pytest.raises(NotFoundError):
            ws.get_depend_bys("nope")

    def test_graph_is_not_public(self, ws):
        assert not hasattr(ws, "graph")

    def test_unknown_dependency_fails_load(self, root):
        _module_with_deps(root, "broken", ["ghost"])
        with pytest.raises(NotFoundError):
            Workspace(root)

    def test_cycle_fails_load(self, root):
        _module_with_deps(root, "a", ["b"])
        _module_with_deps(root, "b", ["a"])
        with pytest.raises(DependencyCycleError):
            Workspace(root)
