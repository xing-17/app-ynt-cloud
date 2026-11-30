from __future__ import annotations

from pathlib import Path

import pulumi
import pytest

from kernel.domain import NotFoundError
from kernel.runtime import (
    ModuleContext,
    ModuleLoadError,
    OutputError,
    StackCoord,
    StackNameError,
    StackOutputs,
    StackProgram,
    Upstream,
    UpstreamError,
)
from kernel.workspace import Workspace


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


_NET = "def build(overlay, upstream):\n    return {'vpc_id': 'v-1', 'stack': overlay.stack}\n"
_APP = (
    "def build(overlay, upstream):\n"
    "    return {'vpc_id': upstream['net']['vpc_id'], 'deps': ','.join(upstream.modules)}\n"
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    _write(tmp_path / "workspace/platforms/p.yml", "platform:\n  name: plat\n  code: pc\n")
    _write(
        tmp_path / "workspace/accounts/a.yml",
        "account:\n  name: acct\n  code: ac\n  provider: alicloud\n  account: '1'\n  region: cn-shanghai\n",
    )
    _write(tmp_path / "workspace/modules/net/module.yml", "module:\n  name: net\n  code: net\n")
    _write(tmp_path / "workspace/modules/net/module.py", _NET)
    _write(
        tmp_path / "workspace/modules/app/module.yml",
        "module:\n  name: app\n  code: app\n  depends_on: [net]\n",
    )
    _write(tmp_path / "workspace/modules/app/module.py", _APP)
    return tmp_path


@pytest.fixture
def ws(root: Path) -> Workspace:
    return Workspace(root)


class _FakeReference:
    created: list[str] = []

    def __init__(self, name: str):
        type(self).created.append(name)
        self.name = name

    def require_output(self, key: str) -> str:
        return f"{self.name}:{key}"


@pytest.fixture(autouse=True)
def _fake_reference(monkeypatch):
    _FakeReference.created = []
    monkeypatch.setattr(pulumi, "StackReference", _FakeReference)


def _coord(module: str, **kwargs) -> StackCoord:
    _fields = {
        "platform": "pc",
        "account": "ac",
        "organization": "organization",
        "stack_name": f"pc-ac-{module}-stack",
        "project": module,
    }
    return StackCoord(module=module, **{**_fields, **kwargs})


class TestConstruction:
    def test_unknown_module_does_not_raise_until_resolved(self, ws):
        _program = StackProgram(_coord("missing"), ws)
        with pytest.raises(NotFoundError):
            _program.context

    def test_creates_no_stack_reference(self, ws):
        StackProgram(_coord("app"), ws)
        assert _FakeReference.created == []


class TestContext:
    def test_is_resolved_from_the_coord(self, ws):
        _context = StackProgram(_coord("app"), ws).context
        assert isinstance(_context, ModuleContext)
        assert (_context.platform.code, _context.account.code, _context.module.code) == (
            "pc",
            "ac",
            "app",
        )
        assert _context.stack == "pc-ac-app-stack"

    def test_is_cached(self, ws):
        _program = StackProgram(_coord("net"), ws)
        assert _program.context is _program.context

    def test_shares_the_workspace_package_store(self, ws):
        assert StackProgram(_coord("net"), ws).context.packages is ws.package_store

    def test_unknown_account_raises(self, ws):
        with pytest.raises(NotFoundError):
            StackProgram(_coord("net", account="nope"), ws).context


class TestUpstream:
    def test_holds_only_declared_dependencies(self, ws):
        _upstream = StackProgram(_coord("app"), ws).upstream
        assert isinstance(_upstream, Upstream)
        assert tuple(_upstream.modules) == ("net",)

    def test_module_without_dependencies_is_empty(self, ws):
        assert tuple(StackProgram(_coord("net"), ws).upstream.modules) == ()

    def test_undeclared_module_cannot_be_read(self, ws):
        with pytest.raises(UpstreamError):
            StackProgram(_coord("net"), ws).upstream["app"]

    def test_is_resolved_lazily_and_cached(self, ws):
        _program = StackProgram(_coord("app"), ws)
        assert _FakeReference.created == []
        assert _program.upstream is _program.upstream
        assert _FakeReference.created == ["organization/net/pc-ac-net-stack"]

    def test_stack_name_uses_the_organization_of_the_coord(self, ws):
        StackProgram(_coord("app", organization="my-org"), ws).upstream
        assert _FakeReference.created == ["my-org/net/pc-ac-net-stack"]

    def test_stack_name_uses_the_project_of_the_dependency(self, root):
        _write(
            root / "workspace/modules/net/module.yml",
            "module:\n  name: net\n  code: net\n  project: shared\n",
        )
        StackProgram(_coord("app"), Workspace(root)).upstream
        assert _FakeReference.created == ["organization/shared/pc-ac-net-stack"]

    def test_reads_outputs_of_the_upstream_stack(self, ws):
        _upstream = StackProgram(_coord("app"), ws).upstream
        assert _upstream["net"]["vpc_id"] == "organization/net/pc-ac-net-stack:vpc_id"


class TestRun:
    def test_returns_the_validated_outputs(self, ws):
        _outputs = StackProgram(_coord("net"), ws, exporter=lambda k, v: None).run()
        assert isinstance(_outputs, StackOutputs)
        assert dict(_outputs) == {"vpc_id": "v-1", "stack": "pc-ac-net-stack"}

    def test_exports_every_output_through_the_exporter(self, ws):
        _exported: dict[str, object] = {}
        StackProgram(_coord("net"), ws, exporter=_exported.__setitem__).run()
        assert _exported == {"vpc_id": "v-1", "stack": "pc-ac-net-stack"}

    def test_exports_with_pulumi_when_no_exporter_is_given(self, ws, monkeypatch):
        _exported: dict[str, object] = {}
        monkeypatch.setattr(pulumi, "export", _exported.__setitem__)
        StackProgram(_coord("net"), ws).run()
        assert _exported == {"vpc_id": "v-1", "stack": "pc-ac-net-stack"}

    def test_build_gets_the_upstream_of_its_dependencies(self, ws):
        _outputs = StackProgram(_coord("app"), ws, exporter=lambda k, v: None).run()
        assert dict(_outputs) == {
            "vpc_id": "organization/net/pc-ac-net-stack:vpc_id",
            "deps": "net",
        }

    def test_builds_on_every_run(self, ws, root):
        _program = StackProgram(_coord("net"), ws, exporter=lambda k, v: None)
        _program.run()
        _write(
            root / "workspace/modules/net/module.py",
            "def build(o, u):\n    return {'changed': 1}\n",
        )
        assert dict(_program.run()) == {"changed": 1}

    def test_unknown_module_raises(self, ws):
        with pytest.raises(NotFoundError):
            StackProgram(_coord("missing"), ws).run()


class TestRunOrder:
    def test_stack_is_checked_before_the_module_is_loaded(self, ws, root):
        _write(root / "workspace/modules/net/module.py", "def extra(): ...\n")
        with pytest.raises(StackNameError):
            StackProgram(_coord("net", stack_name="scratch"), ws).run()

    def test_stack_is_checked_before_the_region(self, ws, monkeypatch):
        _asked: list[str | None] = []

        class _Config:
            def __init__(self, name: str | None = None):
                _asked.append(name)

            def get(self, key: str) -> None:
                return None

        monkeypatch.setattr(pulumi, "Config", _Config)
        with pytest.raises(StackNameError):
            StackProgram(_coord("net", stack_name="scratch"), ws).run()
        assert _asked == []

    def test_invalid_module_is_not_built_or_exported(self, ws, root):
        _write(root / "workspace/modules/net/module.py", "def extra(): ...\n")
        _exported: dict[str, object] = {}
        with pytest.raises(ModuleLoadError):
            StackProgram(_coord("net"), ws, exporter=_exported.__setitem__).run()
        assert _exported == {}

    def test_invalid_output_exports_nothing(self, ws, root):
        _write(
            root / "workspace/modules/net/module.py",
            "def build(o, u):\n    return {'ok_key': 1, 'Bad': 2}\n",
        )
        _exported: dict[str, object] = {}
        with pytest.raises(OutputError):
            StackProgram(_coord("net"), ws, exporter=_exported.__setitem__).run()
        assert _exported == {}
