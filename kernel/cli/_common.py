from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from kernel.domain import Account, IDomainObject, Module, NotFoundError, Platform
from kernel.workspace import Workspace

# A command handler gets the loaded workspace and its parsed arguments
Handler = Callable[[Workspace, argparse.Namespace], int]

# A tree node: its label and its children
Node = tuple[str, Sequence["Node"]]

EMPTY: str = "-"


def info(message: str = "") -> None:
    """
    Status line on stdout, flushed so it stays ordered with the output of child processes.

    """
    print(message, flush=True)


def error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr, flush=True)


def _width(text: str) -> int:
    # CJK characters take two terminal columns
    return sum(2 if unicodedata.east_asian_width(_c) in "WF" else 1 for _c in text)


def _pad(text: str, width: int) -> str:
    return text + " " * (width - _width(text))


def tree(
    root: str,
    children: Sequence[Node],
) -> str:
    """
    Plain-text tree under `root`; a node is `(label, children)`.

    """
    _lines: list[str] = [root]

    def _walk(nodes: Sequence[Node], prefix: str) -> None:
        for _i, (_label, _children) in enumerate(nodes):
            _last: bool = _i == len(nodes) - 1
            _lines.append(f"{prefix}{'└── ' if _last else '├── '}{_label}")
            _walk(_children, prefix + ("    " if _last else "│   "))

    _walk(children, "")
    return "\n".join(_lines)


def fields(
    pairs: Sequence[tuple[str, str]],
) -> list[Node]:
    """
    Leaf nodes `key  value` with aligned keys; pairs with an empty value are left out.

    """
    _shown: list[tuple[str, str]] = [(_k, _v) for _k, _v in pairs if _v]
    _key_width: int = max((_width(_k) for _k, _ in _shown), default=0)
    return [(f"{_pad(_k, _key_width)}  {_v}", []) for _k, _v in _shown]


def dependency_nodes(
    workspace: Workspace,
    label: Callable[[Module], str],
) -> list[Node]:
    """
    Modules nested under the modules they depend on, roots being those depending on none.

    A module reached a second time is not expanded again.

    """
    _seen: set[str] = set()

    def _node(module: Module) -> Node:
        if module.code in _seen:
            return (f"{module.code}  (listed above)", [])
        _seen.add(module.code)
        _dependents: list[Module] = workspace.get_depend_bys(module.code)
        return (label(module), [_node(_m) for _m in _dependents])

    _roots: list[Module] = [_m for _m in workspace.modules if not workspace.get_depend_ons(_m.code)]
    return [_node(_m) for _m in _roots]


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


def add_target_args(
    parser: argparse.ArgumentParser,
) -> None:
    """
    `--plt` and `--acc`, read back by `platform_and_account`.

    """
    parser.add_argument(
        "--plt", metavar="CODE", help="platform code; the default platform when not set"
    )
    parser.add_argument(
        "--acc", metavar="CODE", help="account code; the default account when not set"
    )


def add_module_args(
    parser: argparse.ArgumentParser,
    verb: str,
) -> None:
    """
    `module` and `--with-upstream`, read back by `run_pulumi`.

    """
    parser.add_argument(
        "module",
        nargs="?",
        help="module code; the module of the current directory when not set",
    )
    parser.add_argument(
        "--with-upstream",
        action="store_true",
        help=f"also {verb} every module it depends on, directly or not, dependencies first",
    )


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
) -> Any:
    """
    Register `<name> [list]` and `<name> show <code>`; a bare `<name>` lists.

    Returns the group's action subparsers, for adding more actions.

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
    return _actions
