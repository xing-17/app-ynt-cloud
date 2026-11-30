from __future__ import annotations

import argparse
from typing import Any

from kernel.workspace import Workspace

from ._common import add_module_args, add_target_args
from ._pulumi import run_pulumi


def _preview(workspace: Workspace, args: argparse.Namespace) -> int:
    _options: list[str] = []
    if args.refresh:
        # Refreshes in memory for the diff only; the stack state is not written
        _options.append("--refresh")
    return run_pulumi(workspace, args, "preview", _options)


def register(subparsers: Any) -> None:
    _parser: argparse.ArgumentParser = subparsers.add_parser(
        "preview",
        help="run `pulumi preview` for a module on a platform and account",
        description="Run `pulumi preview` for a module; --plt and --acc fall back to the workspace defaults.",
    )
    add_module_args(_parser, "preview")
    _parser.add_argument(
        "--refresh",
        action="store_true",
        help="refresh the stack against the cloud before the diff, without writing the state",
    )
    add_target_args(_parser)
    _parser.set_defaults(handler=_preview)
