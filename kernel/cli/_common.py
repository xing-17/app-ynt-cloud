from __future__ import annotations

import argparse
import unicodedata
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from kernel.domain import Account, IDomainObject, NotFoundError, Platform
from kernel.workspace import Workspace

# A command handler gets the loaded workspace and its parsed arguments
Handler = Callable[[Workspace, argparse.Namespace], int]

EMPTY: str = "-"


def _width(text: str) -> int:
    # CJK characters take two terminal columns
    return sum(2 if unicodedata.east_asian_width(_c) in "WF" else 1 for _c in text)


def _pad(text: str, width: int) -> str:
    return text + " " * (width - _width(text))


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
) -> str:
    """
    Plain-text table; empty cells show as `-`.

    """
    _rows: list[list[str]] = [[_c or EMPTY for _c in _r] for _r in rows]
    _widths: list[int] = [_width(_h) for _h in headers]
    for _row in _rows:
        for _i, _cell in enumerate(_row):
            _widths[_i] = max(_widths[_i], _width(_cell))
    _lines: list[str] = []
    for _row in [list(headers), *_rows]:
        _cells: list[str] = [_pad(_c, _w) for _c, _w in zip(_row, _widths)]
        _lines.append("  ".join(_cells).rstrip())
    return "\n".join(_lines)


def detail(
    title: str,
    pairs: Sequence[tuple[str, str]],
) -> str:
    """
    Title followed by aligned `key  value` lines; multi-line values are indented under their key.

    """
    _key_width: int = max((_width(_k) for _k, _ in pairs), default=0)
    _lines: list[str] = [title, "-" * _width(title)]
    for _key, _value in pairs:
        _head: str = _pad(_key, _key_width)
        _parts: list[str] = (_value or EMPTY).splitlines() or [EMPTY]
        _lines.append(f"{_head}  {_parts[0]}")
        for _part in _parts[1:]:
            _lines.append(f"{' ' * _key_width}  {_part}")
    return "\n".join(_lines)


def platform_and_account(
    workspace: Workspace,
    args: argparse.Namespace,
) -> tuple[Platform, Account]:
    """
    `--plt` / `--acc`, else the workspace defaults; raises NotFoundError when neither is set.

    """
    _plt: str | None = args.plt or workspace.default_platform
    _acc: str | None = args.acc or workspace.default_account
    if not _plt:
        raise NotFoundError("No platform given and the workspace has no default: use --plt")
    if not _acc:
        raise NotFoundError("No account given and the workspace has no default: use --acc")
    return workspace.get_platform(_plt), workspace.get_account(_acc)


def relative(
    path: Path | None,
    workspace: Workspace,
) -> str:
    if path is None:
        return ""
    try:
        return str(path.relative_to(workspace.root))
    except ValueError:
        return str(path)


def dotenv_state(
    obj: IDomainObject,
    workspace: Workspace,
) -> str:
    """
    Where the object's dotenv file is and how many keys it holds; never the values.

    """
    _path: Path | None = obj.dotenv_path
    if _path is None or not _path.exists():
        return f"{relative(_path, workspace)} (not found)"
    return f"{relative(_path, workspace)} ({len(obj.dotenv)} keys)"


def mapping_lines(
    data: Mapping[str, Any],
) -> str:
    """
    Group summary, e.g. `bucket: datalake` per top-level key; names of the entries only.

    """
    _lines: list[str] = []
    for _key, _value in data.items():
        if isinstance(_value, Mapping):
            _lines.append(f"{_key}: {', '.join(str(_k) for _k in _value) or EMPTY}")
        else:
            _lines.append(f"{_key}: {_value}")
    return "\n".join(_lines)


def tag_lines(
    tags: Mapping[str, str],
) -> str:
    return "\n".join(f"{_k}={_v}" for _k, _v in tags.items())


def add_group(
    subparsers: Any,
    name: str,
    help: str,
    on_list: Handler,
    on_show: Handler,
) -> None:
    """
    Register `<name> [list]` and `<name> show <code>`; a bare `<name>` lists.

    """
    _group: argparse.ArgumentParser = subparsers.add_parser(
        name,
        help=help,
        description=help,
    )
    _group.set_defaults(handler=on_list)
    _actions = _group.add_subparsers(title="actions", metavar="<action>")

    _list: argparse.ArgumentParser = _actions.add_parser("list", help="list all (default)")
    _list.set_defaults(handler=on_list)

    _show: argparse.ArgumentParser = _actions.add_parser("show", help="show one in detail")
    _show.add_argument("code", help="code of the object")
    _show.set_defaults(handler=on_show)
