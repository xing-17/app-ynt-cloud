from __future__ import annotations

from functools import cached_property
from typing import Any, Callable

import pulumi

from kernel.workspace.workspace import Workspace

from ._errors import ProjectNameError, RegionError, StackNameError
from .modulecontext import ModuleContext
from .moduleload import ModuleLoad
from .stackcoord import StackCoord
from .stackoutputs import StackOutputs
from .upstream import Upstream


class StackProgram:
    """
    One module deployed to one stack: what it resolves to, and how it runs.

    Construction has no side effects. `context` and `upstream` are resolved on first
    access and cached, so they can be read without building anything; `run` does the
    work: check the stack, project and region, load `module.py`, call `build`, then validate
    and export what it returns. Upstream stacks are named by `ModuleContext.qualified_stack`,
    so the Pulumi project must be `Module.project` and the stack must be named as
    `ModuleContext.stack` derives it. A provider region in stack config that differs from
    the account's region is also rejected. Otherwise `run` raises.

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
        context (ModuleContext):
            Configuration of the module on the account and platform
        upstream (Upstream):
            Outputs of the stacks of the modules it depends on

    Methods:
    ----------
        run (StackOutputs):
            e.g. `StackProgram(coord, workspace).run()`; raises if the stack name, project,
            region, module or its output is invalid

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
    def context(self) -> ModuleContext:
        return self._context_of(self._coord.module)

    def _context_of(
        self,
        module: str,
    ) -> ModuleContext:
        return ModuleContext(
            platform=self._workspace.get_platform(self._coord.platform),
            account=self._workspace.get_account(self._coord.account),
            module=self._workspace.get_module(module),
            packages=self._workspace.package_store,
        )

    @cached_property
    def upstream(self) -> Upstream:
        _stacks: dict[str, str] = {}
        _module_code: str = self.context.module.code
        for _dep in self._workspace.get_depend_ons(_module_code):
            _dep_context: ModuleContext = self._context_of(_dep.code)
            _stacks[_dep.code] = _dep_context.qualified_stack(self._coord.organization)
        return Upstream.from_stacks(_stacks)

    def run(self) -> StackOutputs:
        self._check_stack()
        self._check_project()
        self._check_region()
        _load: ModuleLoad = ModuleLoad(path=self.context.module.endpoint)
        _build: Callable = _load.build
        _outputs: StackOutputs = StackOutputs.of(
            value=_build(self.context, self.upstream),
        )
        _outputs.export(self._exporter)
        return _outputs

    def _check_stack(self) -> None:
        _expected: str = self.context.stack
        if self._coord.stack_name != _expected:
            raise StackNameError(
                f"Stack is named '{self._coord.stack_name}', expected '{_expected}'; "
                f"create it with `pulumi stack init {_expected}`"
            )

    def _check_project(self) -> None:
        _expected: str = self.context.module.project
        if self._coord.project != _expected:
            raise ProjectNameError(
                f"Pulumi project is named '{self._coord.project}', expected '{_expected}' "
                f"as set by module '{self.context.module.code}'"
            )

    def _check_region(self) -> None:
        _namespace: str = self.context.provider.namespace
        _region: str | None = pulumi.Config(_namespace).get("region")
        if _region is not None and _region != self.context.region:
            raise RegionError(
                f"Config '{_namespace}:region' is '{_region}' but account "
                f"'{self.context.account.code}' is in '{self.context.region}'"
            )
