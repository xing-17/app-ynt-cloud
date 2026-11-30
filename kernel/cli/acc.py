from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Account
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


def _list(workspace: Workspace, args: argparse.Namespace) -> int:
    _rows: list[list[str]] = []
    for _a in workspace.accounts:
        _rows.append(
            [
                _a.code,
                _a.name or "",
                _a.alias,
                _a.provider.value,
                _a.account,
                _a.region,
                _a.description,
            ]
        )
    print(table(["CODE", "NAME", "ALIAS", "PROVIDER", "ACCOUNT", "REGION", "DESCRIPTION"], _rows))
    print(f"\n{len(_rows)} account(s)")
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
