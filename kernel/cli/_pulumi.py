from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

from kernel.bootstrap import Bootstrap, BootstrapContext
from kernel.domain import Account, Module, NotFoundError, Platform
from kernel.runtime.modulecontext import ModuleContext
from kernel.util.environ import IEnviron
from kernel.workspace import Workspace

from ._common import info, platform_and_account, relative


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
    Create the stack when missing, so `pulumi` never stops to ask for it.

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
    info(f"stack {stack} does not exist, creating it\n")
    # --no-select: keep the current stack of the project directory untouched
    _init = [pulumi, "stack", "init", stack, "--no-select", "--cwd", str(path)]
    return subprocess.run(_init, env=env).returncode


def _ensure_config(
    pulumi: str,
    stack: str,
    path: Path,
    env: dict[str, str],
    values: dict[str, str],
) -> int:
    """
    Write the stack coordinates the module reads (`StackCoord.from_pulumi`) into stack config.

    """
    for _key, _value in values.items():
        _set = [pulumi, "config", "set", _key, _value, "--stack", stack, "--cwd", str(path)]
        _code: int = subprocess.run(_set, env=env).returncode
        if _code != 0:
            return _code
    return 0


class PulumiTarget(NamedTuple):
    """
    One module on one account: its context, backend, `pulumi` binary and process environment.

    """

    context: ModuleContext
    backend: Bootstrap
    pulumi: str
    env: dict[str, str]


def pulumi_target(
    workspace: Workspace,
    platform: Platform,
    account: Account,
    module: Module,
) -> PulumiTarget:
    """
    Raises FileNotFoundError when `pulumi` is not on PATH, BootstrapError on a missing credential.

    """
    _context: ModuleContext = ModuleContext(
        platform=platform,
        account=account,
        module=module,
        packages=workspace.package_store,
    )
    _backend: Bootstrap = Bootstrap.for_context(
        BootstrapContext(_context.platform, _context.account)
    )

    _pulumi: str | None = shutil.which("pulumi")
    if _pulumi is None:
        raise FileNotFoundError("`pulumi` not found on PATH")

    # The backend goes through the environment of this one process, never `pulumi login`,
    # whose state is global and would carry this account over to the next command
    _env: dict[str, str] = {
        **IEnviron.to_mapping(),
        **_context.dotenv,
        **_backend.backend_env,
    }
    return PulumiTarget(_context, _backend, _pulumi, _env)


def _run_module(
    workspace: Workspace,
    platform: Platform,
    account: Account,
    module: Module,
    action: str,
    options: list[str],
) -> int:
    _target: PulumiTarget = pulumi_target(workspace, platform, account, module)
    _context: ModuleContext = _target.context
    _backend: Bootstrap = _target.backend
    _pulumi: str = _target.pulumi
    _env: dict[str, str] = _target.env
    _command: list[str] = [
        _pulumi,
        action,
        "--stack",
        _context.stack,
        "--cwd",
        str(module.path),
        *options,
    ]

    info(
        f"platform={_context.platform.code} account={_context.account.code} "
        f"({_context.account_id}, {_context.region}) module={module.code}\n"
        f"stack={_context.stack}\n"
        f"backend={_backend.backend_url}\n"
        f"path={relative(module.path, workspace)}\n"
    )
    _code: int = _ensure_stack(_pulumi, _context.stack, module.path, _env)
    if _code != 0:
        return _code
    _code = _ensure_config(
        _pulumi,
        _context.stack,
        module.path,
        _env,
        {"platform": platform.code, "account": account.code},
    )
    if _code != 0:
        return _code
    return subprocess.run(_command, env=_env).returncode


def run_pulumi(
    workspace: Workspace,
    args: argparse.Namespace,
    action: str,
    options: list[str],
) -> int:
    """
    Run `pulumi <action>` for the module of `args`, or for its upstream modules first
    when `args.with_upstream`; stops at the first module that fails.

    """
    _platform, _account = platform_and_account(workspace, args)
    _module: Module = _module_of(workspace, args.module)
    _modules: list[Module] = [_module]
    if args.with_upstream:
        # Dependencies first, so each run happens after the modules it reads from
        _modules = [*workspace.get_depend_ons(_module.code, transitive=True), _module]
    for _idx, _m in enumerate(_modules):
        if len(_modules) > 1:
            info(f"{'=' * 20} [{_idx + 1}/{len(_modules)}] {_m.code} {'=' * 20}\n")
        _code: int = _run_module(workspace, _platform, _account, _m, action, options)
        if _code != 0:
            return _code
    return 0
