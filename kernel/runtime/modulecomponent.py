from __future__ import annotations

from abc import ABC
from typing import Any, ClassVar

import pulumi

from .modulecontext import ModuleContext
from .upstream import Upstream


class ModuleComponent(
    pulumi.ComponentResource,
    ABC,
):
    """
    Base of the building blocks of a module; one instance builds one resource entry.

    The entry is read from `context.resources[kind][key]` and must carry a `name`.
    Resources keep the entry name as their Pulumi logical name, and outputs are
    exported as `<kind>/<name>/<field>`.

    Attributes:
    ----------
        setting (dict):
            Merged context entry of this component
        name (str):
            `setting["name"]`
        tags (dict[str, str]):
            Context tags updated with the entry tags
        outputs (dict):
            Outputs exported so far

    Args:
    ----------
        context (ModuleContext), upstream (Upstream):
            Passed to the module `build`
        name (str | None):
            Name of the resource entry, default is `None`

    Methods:
    ----------
        build (Mapping):
            Create the resources and return the outputs

    """

    type_token: ClassVar[str]  # eg. "ynt:network:Vpc"

    def __init__(
        self,
        context: ModuleContext,
        upstream: Upstream,
        name: str | None = None,
        opts: pulumi.ResourceOptions | None = None,
    ):
        super().__init__(
            self.type_token,
            name=self._resolve_name(name),
            props=None,
            opts=opts,
        )
        self.context: ModuleContext = context
        self.upstream: Upstream = upstream
        self._outputs: dict[str, pulumi.Input[Any]] = {}

    def _resolve_name(
        self,
        value: str | None = None,
    ) -> str:
        if value is not None:
            return value
        else:
            _name = str(self.__class__.__name__).lower()
            return _name

    @property
    def outputs(self) -> dict[str, pulumi.Input[Any]]:
        return dict(self._outputs)

    @property
    def child_opts(self) -> pulumi.ResourceOptions:
        return pulumi.ResourceOptions(parent=self)

    def export(
        self,
        key: str,
        value: pulumi.Input[Any],
    ) -> None:
        self._outputs[f"{key}"] = value

    def seal(self) -> None:
        # invoke at the end of __init__ in
        # the subclass to register outputs
        self.register_outputs(self._outputs)
