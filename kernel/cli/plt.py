from __future__ import annotations

import argparse
from typing import Any

from kernel.domain import Platform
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
    for _p in workspace.platforms:
        _rows.append(
            [_p.code, _p.name or "", _p.alias, _p.account or "", _p.region or "", _p.description]
        )
    print(table(["CODE", "NAME", "ALIAS", "ACCOUNT", "REGION", "DESCRIPTION"], _rows))
    print(f"\n{len(_rows)} platform(s); `-` in ACCOUNT / REGION means inherited from the account")
    return 0


def _show(workspace: Workspace, args: argparse.Namespace) -> int:
    _p: Platform = workspace.get_platform(args.code)
    _inherit: str = "(inherited from the account)"
    print(
        detail(
            f"Platform {_p.headline}",
            [
                ("code", _p.code),
                ("name", _p.name or ""),
                ("alias", _p.alias),
                ("description", _p.description),
                ("account", _p.account or _inherit),
                ("region", _p.region or _inherit),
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
