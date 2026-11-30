from __future__ import annotations

from typing import Any, Mapping

import pulumi

from kernel.runtime import ModuleContext, Upstream

from .components import Bucket


def build(
    context: ModuleContext,
    upstream: Upstream,
) -> Mapping[str, pulumi.Input[Any]]:
    bucket = Bucket(
        context,
        upstream,
        name="bucket",
        opts=None,
    )
    return {
        **bucket.outputs,
    }
