from __future__ import annotations

from abc import ABC
from typing import Any

import pulumi

from .overlay import Overlay
from .upstream import Upstream


class ModuleComponent(ABC):
    """
    Base of the building blocks of a module; one instance builds one resource entry.

    The entry is read from `overlay.resources[kind][key]` and must carry a `name`.
    Resources keep the entry name as their Pulumi logical name, and outputs are
    exported as `<kind>/<name>/<field>`.

    Attributes:
    ----------
        setting (dict):
            Merged overlay entry of this component
        name (str):
            `setting["name"]`
        tags (dict[str, str]):
            Overlay tags updated with the entry tags
        outputs (dict):
            Outputs exported so far

    Args:
    ----------
        overlay (Overlay), upstream (Upstream):
            Passed to the module `build`
        name (str | None):
            Name of the resource entry, default is `None`

    Methods:
    ----------
        build (Mapping):
            Create the resources and return the outputs

    """

    def __init__(
        self,
        overlay: Overlay,
        upstream: Upstream,
    ):
        self.overlay: Overlay = overlay
        self.upstream: Upstream = upstream
        self._outputs: dict[str, pulumi.Input[Any]] = {}

    @property
    def outputs(self) -> dict[str, pulumi.Input[Any]]:
        return dict(self._outputs)

    def export(
        self,
        key: str,
        value: pulumi.Input[Any],
    ) -> None:
        self._outputs[f"{key}"] = value
