from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from kernel.bootstrap import Bootstrap, BootstrapContext
from kernel.domain import Module, NotFoundError
from kernel.runtime.modulecontext import ModuleContext
from kernel.util.environ import IEnviron
from kernel.workspace import Workspace

from ._common import platform_and_account, relative


def _module_of(workspace: Workspace, ref: str | None) -> Module:
    if ref:
        return workspace.get_module(ref)
    try:
        return workspace.get_module_at(Path.cwd())
    except NotFoundError:
        raise NotFoundError(
            "No module given and the current directory is not a module directory"
        ) from None


def _ensure_stack(
    pulumi: str,
    stack: str,
    path: Path,
    env: dict[str, str],
) -> int:
    """
    Create the stack when missing, so `pulumi preview` never stops to ask for it.

    """
    _ls = subprocess.run(
        [pulumi, "stack", "ls", "--output", "json", "--cwd", str(path)],
        env=env,
        capture_output=True,
        text=True,
    )
    if _ls.returncode != 0:
        print(_ls.stderr, end="", file=sys.stderr)
        return _ls.returncode
    _names: list[str] = [_s["name"] for _s in json.loads(_ls.stdout or "[]")]
    if any(_n == stack or _n.endswith(f"/{stack}") for _n in _names):
        return 0
    print(f"stack {stack} does not exist, creating it\n", flush=True)
    # --no-select: keep the current stack of the project directory untouched
    _init = [pulumi, "stack", "init", stack, "--no-select", "--cwd", str(path)]
    return subprocess.run(_init, env=env).returncode


def _preview(workspace: Workspace, args: argparse.Namespace) -> int:
    _platform, _account = platform_and_account(workspace, args)
    _module: Module = _module_of(workspace, args.module)
    _context: ModuleContext = ModuleContext(
        platform=_platform,
        account=_account,
        module=_module,
        packages=workspace.package_store,
    )
    _backend: Bootstrap = Bootstrap.for_context(
        BootstrapContext(_context.platform, _context.account)
    )

    _pulumi: str | None = shutil.which("pulumi")
    if _pulumi is None:
        print("error: `pulumi` not found on PATH", file=sys.stderr)
        return 1

    # The backend goes through the environment of this one process, never `pulumi login`,
    # whose state is global and would carry this account over to the next command
    _env: dict[str, str] = {
        **IEnviron.to_mapping(),
        **_context.dotenv,
        **_backend.backend_env,
    }
    _command: list[str] = [
        _pulumi,
        "preview",
        "--stack",
        _context.stack,
        "--cwd",
        str(_module.path),
    ]

    print(
        f"platform={_context.platform.code} account={_context.account.code} "
        f"({_context.account_id}, {_context.region}) module={_module.code}\n"
        f"stack={_context.stack}\n"
        f"backend={_backend.backend_url}\n"
        f"path={relative(_module.path, workspace)}\n",
        flush=True,
    )
    _code: int = _ensure_stack(_pulumi, _context.stack, _module.path, _env)
    if _code != 0:
        return _code
    return subprocess.run(_command, env=_env).returncode


def register(subparsers: Any) -> None:
    _parser: argparse.ArgumentParser = subparsers.add_parser(
        "preview",
        help="run `pulumi preview` for a module on a platform and account",
        description="Run `pulumi preview` for a module; --plt and --acc fall back to the workspace defaults.",
    )
    _parser.add_argument(
        "module",
        nargs="?",
        help="module code; the module of the current directory when not set",
    )
    _parser.add_argument(
        "--plt", metavar="CODE", help="platform code; the default platform when not set"
    )
    _parser.add_argument(
        "--acc", metavar="CODE", help="account code; the default account when not set"
    )
    _parser.set_defaults(handler=_preview)
