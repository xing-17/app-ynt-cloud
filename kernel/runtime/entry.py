from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from kernel.domain import Module
from kernel.workspace.workspace import Workspace

from .stackcoord import StackCoord
from .stackoutputs import StackOutputs
from .stackprogram import StackProgram


def program(
    coord: StackCoord,
    workspace: Workspace,
    exporter: Callable[[str, Any], None] | None = None,
) -> StackOutputs:
    """
    Run one module inside a Pulumi program: build its resources, then export its outputs.

    The shared entry of Pulumi, CLI and CI; they only differ in how they get `coord`.
    See `StackProgram` for the steps.

    Args:
    ----------
        coord (StackCoord):
            Which stack to deploy: platform, account and module
        workspace (Workspace):
            Source of the platform, account and module definitions
        exporter (Callable[[str, Any], None] | None):
            Replaces `pulumi.export`, e.g. in tests

    """
    _program: StackProgram = StackProgram(
        coord=coord,
        workspace=workspace,
        exporter=exporter,
    )
    return _program.run()


def run() -> None:
    """
    Entry for a module's `__main__.py`, so that `pulumi up` runs from its directory.

    The module is the one whose directory is the working directory, which Pulumi sets
    to the project directory, so nothing about it is kept in stack config.
    Credentials are taken from the shell environment as usual.
    """
    _workspace: Workspace = Workspace()
    _module: Module = _workspace.get_module_at(Path.cwd())
    program(
        coord=StackCoord.from_pulumi(_module.code),
        workspace=_workspace,
    )
