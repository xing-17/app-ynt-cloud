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
    info,
    mapping_lines,
    relative,
    tag_lines,
    tree,
)
from ._scaffold import scaffold_module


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


def _new(workspace: Workspace, args: argparse.Namespace) -> int:
    _path = scaffold_module(
        workspace,
        args.code,
        name=args.name,
        description=args.description,
        depends_on=args.depends_on,
    )
    info(f"created module '{args.code}' at {relative(_path, workspace)}")
    info(f"next: uv sync, then `ynt preview {args.code}` (creates the stack if missing)")
    return 0


def register(subparsers: Any) -> None:
    _actions = add_group(subparsers, "mod", "modules", _list, _show)
    _new_parser: argparse.ArgumentParser = _actions.add_parser(
        "new", help="create a skeleton module"
    )
    _new_parser.add_argument("code", help="code of the new module; also its directory name")
    _new_parser.add_argument("--name", help="display name; the code when not set")
    _new_parser.add_argument("--description", default="", help="module description")
    _new_parser.add_argument(
        "--depends-on",
        action="append",
        default=[],
        metavar="CODE",
        help="code of a module to deploy first; repeatable",
    )
    _new_parser.set_defaults(handler=_new)
