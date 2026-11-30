from __future__ import annotations

import argparse
from typing import Any

from kernel.bootstrap import (
    Bootstrap,
    BootstrapContext,
    BootstrapResult,
)
from kernel.workspace import Workspace

from ._common import platform_and_account


def _bootstrap(workspace: Workspace, args: argparse.Namespace) -> int:
    _platform, _account = platform_and_account(workspace, args)
    _context: BootstrapContext = BootstrapContext(platform=_platform, account=_account)
    print(
        f"platform={_context.platform.code} account={_context.account.code} "
        f"({_context.account_id}, {_context.region})\n"
        f"state_bucket={_context.state_bucket}\n",
        flush=True,
    )
    _result: BootstrapResult = Bootstrap.for_context(_context).ensure_state_backend()
    _state: str = "created" if _result.created else "already exists"
    print(f"state bucket {_state}: {_result.backend_url}")
    return 0


def register(subparsers: Any) -> None:
    _parser: argparse.ArgumentParser = subparsers.add_parser(
        "bootstrap",
        help="create the Pulumi state bucket of an account if missing; safe to repeat",
        description="Bootstrap an account for a platform; --plt and --acc fall back to the workspace defaults.",
    )
    _parser.add_argument(
        "--plt", metavar="CODE", help="platform code; the default platform when not set"
    )
    _parser.add_argument(
        "--acc", metavar="CODE", help="account code; the default account when not set"
    )
    _parser.set_defaults(handler=_bootstrap)
