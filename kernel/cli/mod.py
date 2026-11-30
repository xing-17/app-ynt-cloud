from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Module
from kernel.workspace import Workspace

from ._common import (
    add_group,
    detail,
    dotenv_state,
    mapping_lines,
    relative,
    table,
    tag_lines,
)


def _codes(modules: list[Module]) -> str:
    return ", ".join(_m.code for _m in modules)


def _list(workspace: Workspace, args: argparse.Namespace) -> int:
    _rows: list[list[str]] = []
    for _m in workspace.modules:
        _rows.append(
            [
                _m.code,
                _m.project or "",
                _codes(workspace.get_depend_ons(_m.code)),
                _codes(workspace.get_depend_bys(_m.code)),
                relative(_m.path, workspace),
            ]
        )
    print(table(["CODE", "PROJECT", "DEPENDS_ON", "DEPENDED_BY", "PATH"], _rows))
    print(f"\n{len(_rows)} module(s)")
    return 0


def _show(workspace: Workspace, args: argparse.Namespace) -> int:
    _m: Module = workspace.get_module(args.code)
    print(
        detail(
            f"Module {_m.headline}",
            [
                ("code", _m.code),
                ("name", _m.name or ""),
                ("alias", _m.alias),
                ("description", _m.description),
                ("project", _m.project or ""),
                ("depends on", _codes(workspace.get_depend_ons(_m.code, transitive=True))),
                ("depended by", _codes(workspace.get_depend_bys(_m.code, transitive=True))),
                ("path", relative(_m.path, workspace)),
                (
                    "endpoint",
                    f"{relative(_m.endpoint, workspace)}{'' if _m.endpoint.exists() else ' (not found)'}",
                ),
                ("source", relative(_m.source, workspace)),
                ("dotenv", dotenv_state(_m, workspace)),
                ("resources", mapping_lines(_m.resources)),
                ("tags", tag_lines(_m.tags)),
            ],
        )
    )
    return 0


def register(subparsers: Any) -> None:
    add_group(subparsers, "mod", "modules", _list, _show)
