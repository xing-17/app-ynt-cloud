from __future__ import annotations

from typing import Any, Callable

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

    Credentials are taken from the shell environment as usual.
    """
    program(
        coord=StackCoord.from_pulumi(),
        workspace=Workspace(),
    )
