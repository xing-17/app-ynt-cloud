from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Module
from kernel.workspace import Workspace

from ._common import (
    Node,
    add_group,
    dependency_nodes,
    detail,
    dotenv_state,
    mapping_lines,
    relative,
    tag_lines,
    tree,
)


def _codes(modules: list[Module]) -> str:
    return ", ".join(_m.code for _m in modules)


def _list(workspace: Workspace, args: argparse.Namespace) -> int:
    def _label(module: Module) -> str:
        return f"{module.code}  {relative(module.path, workspace)}"

    _nodes: list[Node] = dependency_nodes(workspace, _label)
    print(tree(f"modules ({len(workspace.modules)}), nested under what they depend on", _nodes))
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
