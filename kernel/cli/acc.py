from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Account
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


def _list(workspace: Workspace, args: argparse.Namespace) -> int:
    _nodes: list[Node] = []
    for _a in workspace.accounts:
        _label: str = f"{_a.code}  {_a.name}" if _a.name else _a.code
        _pairs: list[tuple[str, str]] = [
            ("alias", _a.alias),
            ("provider", _a.provider.value),
            ("account", _a.account),
            ("region", _a.region),
            ("description", _a.description),
        ]
        _nodes.append((_label, fields(_pairs)))
    print(tree(f"accounts ({len(_nodes)})", _nodes))
    return 0


def _show(workspace: Workspace, args: argparse.Namespace) -> int:
    _a: Account = workspace.get_account(args.code)
    print(
        detail(
            f"Account {_a.headline}",
            [
                ("code", _a.code),
                ("name", _a.name or ""),
                ("alias", _a.alias),
                ("description", _a.description),
                ("provider", _a.provider.value),
                ("account", _a.account),
                ("region", _a.region),
                ("bootstrap", mapping_lines(_a.bootstrap)),
                ("source", relative(_a.source, workspace)),
                ("dotenv", dotenv_state(_a, workspace)),
                ("resources", mapping_lines(_a.resources)),
                ("tags", tag_lines(_a.tags)),
            ],
        )
    )
    return 0


def register(subparsers: Any) -> None:
    add_group(subparsers, "acc", "accounts", _list, _show)
