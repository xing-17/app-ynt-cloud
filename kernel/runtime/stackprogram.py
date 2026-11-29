from __future__ import annotations

from functools import cached_property
from typing import Any, Callable

import pulumi

from kernel.workspace.workspace import Workspace

from ._errors import StackNameError
from .moduleload import ModuleLoad
from .overlay import Overlay
from .stackcoord import StackCoord
from .stackoutputs import StackOutputs
from .upstream import Upstream


class StackProgram:
    """
    One module deployed to one stack: what it resolves to, and how it runs.

    Construction has no side effects. `overlay` and `upstream` are resolved on first
    access and cached, so they can be read without building anything; `run` does the
    work: check the stack and region, load `module.py`, call `build`, then validate and
    export what it returns. Upstream stacks are named by `Overlay.qualified_stack`, so
    a module's Pulumi project name must equal its `Module.project`, which is not checked,
    and its stack must be named as `Overlay.stack` derives it, otherwise `run` raises.
    A region that does not match only warns.

    Args:
    ----------
        coord (StackCoord):
            Which stack to deploy: platform, account and module
        workspace (Workspace):
            Source of the platform, account and module definitions
        exporter (Callable[[str, Any], None] | None):
            Replaces `pulumi.export`, e.g. in tests

    Attributes:
    ----------
        overlay (Overlay):
            Configuration of the module on the account and platform
        upstream (Upstream):
            Outputs of the stacks of the modules it depends on

    Methods:
    ----------
        run (StackOutputs):
            e.g. `StackProgram(coord, workspace).run()`; raises if the stack name, the
            module or its output is invalid

    """

    def __init__(
        self,
        coord: StackCoord,
        workspace: Workspace | None = None,
        exporter: Callable[[str, Any], None] | None = None,
    ):
        self._coord: StackCoord = coord
        self._workspace: Workspace = workspace or Workspace()
        self._exporter: Callable[[str, Any], None] | None = exporter

    @cached_property
    def overlay(self) -> Overlay:
        return self._overlay_of(self._coord.module)

    def _overlay_of(
        self,
        module: str,
    ) -> Overlay:
        return Overlay(
            platform=self._workspace.get_platform(self._coord.platform),
            account=self._workspace.get_account(self._coord.account),
            module=self._workspace.get_module(module),
            packages=self._workspace.package_store,
        )

    @cached_property
    def upstream(self) -> Upstream:
        _stacks: dict[str, str] = {}
        _module_code: str = self.overlay.module.code
        for _dep in self._workspace.get_depend_ons(_module_code):
            _dep_overlay: Overlay = self._overlay_of(_dep.code)
            _stacks[_dep.code] = _dep_overlay.qualified_stack(self._coord.organization)
        return Upstream.from_stacks(_stacks)

    def run(self) -> StackOutputs:
        self._check_stack()
        self._check_region()
        _load: ModuleLoad = ModuleLoad(path=self.overlay.module.endpoint)
        _build: Callable = _load.build
        _outputs: StackOutputs = StackOutputs.of(
            value=_build(self.overlay, self.upstream),
        )
        _outputs.export(self._exporter)
        return _outputs

    def _check_stack(self) -> None:
        _expected: str = self.overlay.stack
        if self._coord.stack_name != _expected:
            raise StackNameError(
                f"Stack is named '{self._coord.stack_name}', expected '{_expected}'; "
                f"create it with `pulumi stack init {_expected}`"
            )

    def _check_region(self) -> None:
        _namespace: str = self.overlay.provider.namespace
        _region: str | None = pulumi.Config(_namespace).get("region")
        if _region is not None and _region != self.overlay.region:
            pulumi.log.warn(
                f"Config '{_namespace}:region' is '{_region}' but account "
                f"'{self.overlay.account.code}' is in '{self.overlay.region}'"
            )
