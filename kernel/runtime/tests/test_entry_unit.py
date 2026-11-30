from __future__ import annotations

from pathlib import Path

import pulumi
import pytest

from kernel.domain import NotFoundError
from kernel.runtime import (
    ModuleLoadError,
    OutputError,
    ProjectNameError,
    RegionError,
    StackCoord,
    StackNameError,
    StackProgram,
    program,
)
from kernel.workspace import Workspace


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


_NET = "def build(overlay, upstream):\n    return {'vpc_id': 'v-1', 'stack': overlay.stack}\n"
_APP = "def build(overlay, upstream):\n    return {'vpc_id': upstream['net']['vpc_id']}\n"


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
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
    return Workspace(tmp_path)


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


def _run(ws: Workspace, module: str, **kwargs):
    _exported: dict[str, object] = {}
    program(_coord(module, **kwargs), ws, exporter=_exported.__setitem__)
    return _exported


class TestProgram:
    def test_exports_what_build_returns(self, ws):
        assert _run(ws, "net") == {"vpc_id": "v-1", "stack": "pc-ac-net-stack"}

    def test_returns_validated_outputs(self, ws):
        _outputs = program(_coord("net"), ws, exporter=lambda k, v: None)
        assert dict(_outputs) == {"vpc_id": "v-1", "stack": "pc-ac-net-stack"}

    def test_module_without_target(self, ws):
        _run(ws, "net")
        assert _FakeReference.created == []

    def test_dependency_outputs_come_from_the_upstream_stack(self, ws):
        assert _run(ws, "app") == {"vpc_id": "organization/net/pc-ac-net-stack:vpc_id"}
        assert _FakeReference.created == ["organization/net/pc-ac-net-stack"]

    def test_organization_is_used_in_the_stack_name(self, ws):
        program(_coord("app", organization="my-org"), ws, exporter=lambda k, v: None)
        assert _FakeReference.created == ["my-org/net/pc-ac-net-stack"]

    def test_unknown_module_raises(self, ws):
        with pytest.raises(NotFoundError):
            _run(ws, "missing")

    def test_context_shares_the_workspace_package_store(self, ws):
        _program = StackProgram(_coord("net"), ws)
        assert _program.context.packages is ws.package_store

    def test_unknown_platform_raises(self, ws):
        with pytest.raises(NotFoundError):
            program(_coord("net", platform="nope"), ws, exporter=lambda k, v: None)

    def test_invalid_build_output_raises(self, ws, tmp_path):
        _write(
            tmp_path / "workspace/modules/net/module.py",
            "def build(o, u):\n    return {'Bad': 1}\n",
        )
        with pytest.raises(OutputError):
            _run(ws, "net")

    def test_module_convention_is_enforced(self, ws, tmp_path):
        _write(tmp_path / "workspace/modules/net/module.py", "def extra(): ...\n")
        with pytest.raises(ModuleLoadError):
            _run(ws, "net")

    def test_nothing_is_exported_when_build_fails(self, ws, tmp_path):
        _write(
            tmp_path / "workspace/modules/net/module.py",
            "def build(o, u):\n    raise RuntimeError('x')\n",
        )
        _exported: dict[str, object] = {}
        with pytest.raises(RuntimeError):
            program(_coord("net"), ws, exporter=_exported.__setitem__)
        assert _exported == {}


class TestProgramStackName:
    def test_matching_stack_runs(self, ws):
        assert _run(ws, "net", stack_name="pc-ac-net-stack")["vpc_id"] == "v-1"

    def test_differing_stack_raises_with_expected_name(self, ws):
        with pytest.raises(StackNameError, match="'scratch'.*'pc-ac-net-stack'"):
            _run(ws, "net", stack_name="scratch")

    def test_nothing_is_exported_when_stack_differs(self, ws):
        _exported: dict[str, object] = {}
        with pytest.raises(StackNameError):
            program(_coord("net", stack_name="scratch"), ws, exporter=_exported.__setitem__)
        assert _exported == {}


class TestProgramProjectName:
    def test_module_project_defaults_to_its_code(self, ws):
        assert _run(ws, "net", project="net")["vpc_id"] == "v-1"

    def test_differing_project_raises_with_expected_name(self, ws):
        with pytest.raises(ProjectNameError, match="'other'.*'net'"):
            _run(ws, "net", project="other")

    def test_project_set_by_the_module_is_expected(self, ws, tmp_path):
        _write(
            tmp_path / "workspace/modules/net/module.yml",
            "module:\n  name: net\n  code: net\n  project: shared\n",
        )
        assert _run(Workspace(tmp_path), "net", project="shared")["vpc_id"] == "v-1"
        with pytest.raises(ProjectNameError):
            _run(Workspace(tmp_path), "net", project="net")

    def test_nothing_is_exported_when_project_differs(self, ws):
        _exported: dict[str, object] = {}
        with pytest.raises(ProjectNameError):
            program(_coord("net", project="other"), ws, exporter=_exported.__setitem__)
        assert _exported == {}


class TestProgramRegion:
    @pytest.fixture
    def config(self, monkeypatch) -> dict[str, str]:
        _values: dict[str, str] = {}

        class _Config:
            def __init__(self, name: str | None = None):
                self.name = name

            def get(self, key: str) -> str | None:
                return _values.get(f"{self.name}:{key}")

        monkeypatch.setattr(pulumi, "Config", _Config)
        return _values

    def test_matching_region_runs(self, ws, config):
        config["alicloud:region"] = "cn-shanghai"
        assert _run(ws, "net")["vpc_id"] == "v-1"

    def test_unset_region_runs(self, ws, config):
        assert _run(ws, "net")["vpc_id"] == "v-1"

    def test_differing_region_raises_under_the_provider_namespace(self, ws, config):
        config["alicloud:region"] = "cn-beijing"
        with pytest.raises(RegionError, match="alicloud:region.*'cn-shanghai'"):
            _run(ws, "net")

    def test_nothing_is_exported_when_region_differs(self, ws, config):
        config["alicloud:region"] = "cn-beijing"
        _exported: dict[str, object] = {}
        with pytest.raises(RegionError):
            program(_coord("net"), ws, exporter=_exported.__setitem__)
        assert _exported == {}

    def test_other_provider_namespace_is_ignored(self, ws, config):
        config["aws:region"] = "us-east-1"
        assert _run(ws, "net")["vpc_id"] == "v-1"
