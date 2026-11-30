from __future__ import annotations

import argparse
from typing import Any

from kernel.workspace import Workspace

from ._common import add_module_args, add_target_args
from ._pulumi import run_pulumi


def _deploy(workspace: Workspace, args: argparse.Namespace) -> int:
    # `pulumi up` always shows the preview first and then asks to confirm
    _options: list[str] = []
    if not args.no_refresh:
        _options.append("--refresh")
    if args.yes:
        _options.append("--yes")
    return run_pulumi(workspace, args, "up", _options)


def register(subparsers: Any) -> None:
    _parser: argparse.ArgumentParser = subparsers.add_parser(
        "deploy",
        help="run `pulumi up` for a module on a platform and account",
        description=(
            "Run `pulumi up` for a module: refresh, preview, then ask to confirm. "
            "--plt and --acc fall back to the workspace defaults."
        ),
    )
    add_module_args(_parser, "deploy")
    _parser.add_argument(
        "--no-refresh",
        action="store_true",
        help="do not refresh the stack against the cloud first",
    )
    _parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="apply right after the preview without asking to confirm",
    )
    add_target_args(_parser)
    _parser.set_defaults(handler=_deploy)
