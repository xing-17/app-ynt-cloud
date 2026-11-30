from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Platform
from kernel.workspace import Workspace

from ._common import (
    Node,
    add_group,
    detail,
    dotenv_state,
    fields,
    mapping_lines,
    relative,
    tag_lines,
    tree,
)

_INHERIT: str = "(inherited from the account)"


def _list(workspace: Workspace, args: argparse.Namespace) -> int:
    _nodes: list[Node] = []
    for _p in workspace.platforms:
        _label: str = f"{_p.code}  {_p.name}" if _p.name else _p.code
        _pairs: list[tuple[str, str]] = [
            ("alias", _p.alias),
            ("account", _p.account or _INHERIT),
            ("region", _p.region or _INHERIT),
            ("description", _p.description),
        ]
        _nodes.append((_label, fields(_pairs)))
    print(tree(f"platforms ({len(_nodes)})", _nodes))
    return 0


def _show(workspace: Workspace, args: argparse.Namespace) -> int:
    _p: Platform = workspace.get_platform(args.code)
    print(
        detail(
            f"Platform {_p.headline}",
            [
                ("code", _p.code),
                ("name", _p.name or ""),
                ("alias", _p.alias),
                ("description", _p.description),
                ("account", _p.account or _INHERIT),
                ("region", _p.region or _INHERIT),
                ("source", relative(_p.source, workspace)),
                ("dotenv", dotenv_state(_p, workspace)),
                ("resources", mapping_lines(_p.resources)),
                ("tags", tag_lines(_p.tags)),
            ],
        )
    )
    return 0


def register(subparsers: Any) -> None:
    add_group(subparsers, "plt", "platforms", _list, _show)
