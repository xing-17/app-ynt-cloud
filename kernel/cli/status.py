from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from typing import Any, NamedTuple

from kernel.bootstrap import Bootstrap, BootstrapContext
from kernel.domain import Account, Module, Platform
from kernel.workspace import Workspace

from ._common import (
    Node,
    add_target_args,
    dependency_nodes,
    fields,
    platform_and_account,
    relative,
    tree,
)
from ._pulumi import PulumiTarget, pulumi_target


class _State(NamedTuple):
    kind: str
    resources: int = 0
    updated: str = ""
    problem: str = ""

    @property
    def text(self) -> str:
        if self.kind == "error":
            return f"error: {self.problem}"
        if self.kind != "deployed":
            return self.kind
        _text: str = f"deployed, {self.resources} resources"
        return f"{_text}, updated {self.updated}" if self.updated else _text


def _local(stamp: str | None) -> str:
    if not stamp:
        return ""
    try:
        return datetime.fromisoformat(stamp).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return stamp


def _problem(stderr: str, code: int) -> str:
    _lines: list[str] = stderr.strip().splitlines()
    return _lines[0].removeprefix("error: ") if _lines else f"pulumi exited with {code}"


class _Reader:
    """
    Read-only view of the stacks of one platform and account; each module is read once.

    """

    def __init__(self, workspace: Workspace, platform: Platform, account: Account):
        self._workspace: Workspace = workspace
        self._platform: Platform = platform
        self._account: Account = account
        self._targets: dict[str, PulumiTarget] = {}
        self._states: dict[str, _State] = {}

    def target(self, module: Module) -> PulumiTarget:
        if module.code not in self._targets:
            self._targets[module.code] = pulumi_target(
                self._workspace, self._platform, self._account, module
            )
        return self._targets[module.code]

    def state(self, module: Module) -> _State:
        if module.code not in self._states:
            self._states[module.code] = self._read(module)
        return self._states[module.code]

    def _read(self, module: Module) -> _State:
        _target: PulumiTarget = self.target(module)
        _stack: str = _target.context.stack
        # Never `pulumi stack init` here: a status must not create anything
        _ls = subprocess.run(
            [_target.pulumi, "stack", "ls", "--output", "json", "--cwd", str(module.path)],
            env=_target.env,
            capture_output=True,
            text=True,
        )
        if _ls.returncode != 0:
            return _State("error", problem=_problem(_ls.stderr, _ls.returncode))
        for _entry in json.loads(_ls.stdout or "[]"):
            _name: str = _entry["name"]
            if _name == _stack or _name.endswith(f"/{_stack}"):
                _count: int = int(_entry.get("resourceCount") or 0)
                _updated: str = _local(_entry.get("lastUpdate"))
                return _State("deployed" if _count else "empty stack", _count, _updated)
        return _State("no stack")

    def outputs(self, module: Module) -> list[Node]:
        _target: PulumiTarget = self.target(module)
        # Secret outputs stay masked: `--show-secrets` is not passed
        _out = subprocess.run(
            [
                _target.pulumi,
                "stack",
                "output",
                "--json",
                "--stack",
                _target.context.stack,
                "--cwd",
                str(module.path),
            ],
            env=_target.env,
            capture_output=True,
            text=True,
        )
        if _out.returncode != 0:
            return [(f"error: {_problem(_out.stderr, _out.returncode)}", [])]
        _data: dict[str, Any] = json.loads(_out.stdout or "{}")
        return fields(
            [
                (_k, _v if isinstance(_v, str) else json.dumps(_v, ensure_ascii=False))
                for _k, _v in _data.items()
            ]
        )


def _module_node(workspace: Workspace, reader: _Reader, module: Module) -> Node:
    _state: _State = reader.state(module)
    _children: list[Node] = fields(
        [
            ("stack", reader.target(module).context.stack),
            ("path", relative(module.path, workspace)),
        ]
    )
    if _state.kind == "deployed":
        _outputs: list[Node] = reader.outputs(module)
        _children.append(("outputs" if _outputs else "outputs (none)", _outputs))
    _links: list[tuple[str, list[Module]]] = [
        ("depends on", workspace.get_depend_ons(module.code)),
        ("depended by", workspace.get_depend_bys(module.code)),
    ]
    for _title, _modules in _links:
        if _modules:
            _nodes: list[Node] = [(f"{_m.code}  {reader.state(_m).text}", []) for _m in _modules]
            _children.append((_title, _nodes))
    return (f"{module.code}  {_state.text}", _children)


def _status(workspace: Workspace, args: argparse.Namespace) -> int:
    _platform, _account = platform_and_account(workspace, args)
    _context: BootstrapContext = BootstrapContext(_platform, _account)
    _backend: Bootstrap = Bootstrap.for_context(_context)
    _reader: _Reader = _Reader(workspace, _platform, _account)

    _root: str = f"{_platform.code} / {_account.code}  ({_context.account_id}, {_context.region})"
    _children: list[Node] = fields([("backend", _backend.backend_url)])
    if args.module:
        _children.append(_module_node(workspace, _reader, workspace.get_module(args.module)))
    else:

        def _label(module: Module) -> str:
            return f"{module.code}  {_reader.state(module).text}"

        _nodes: list[Node] = dependency_nodes(workspace, _label)
        _children.append((f"modules ({len(workspace.modules)})", _nodes))
    print(tree(_root, _children))
    return 0


def register(subparsers: Any) -> None:
    _parser: argparse.ArgumentParser = subparsers.add_parser(
        "status",
        help="show what is deployed for a platform and account, read-only",
        description=(
            "Show the stack of every module, nested under the modules it depends on, "
            "or the detail of one module; nothing is created or refreshed. "
            "--plt and --acc fall back to the workspace defaults."
        ),
    )
    _parser.add_argument(
        "module",
        nargs="?",
        help="module code; every module when not set",
    )
    add_target_args(_parser)
    _parser.set_defaults(handler=_status)
