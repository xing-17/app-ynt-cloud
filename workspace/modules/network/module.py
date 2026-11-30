from __future__ import annotations

from typing import Any, Mapping

import pulumi

from kernel.runtime import ModuleContext, Upstream

from .components import Vpc


def build(
    context: ModuleContext,
    upstream: Upstream,
) -> Mapping[str, pulumi.Input[Any]]:
    vpc = Vpc(
        context,
        upstream,
        name="vpc",
        opts=None,
    )
    return {
        **vpc.outputs,
    }
