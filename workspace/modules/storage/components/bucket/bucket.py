from __future__ import annotations

from typing import Any, ClassVar

import pulumi
from pulumi_alicloud import oss

from kernel.runtime import ModuleComponent
from kernel.runtime.modulecontext import ModuleContext
from kernel.runtime.upstream import Upstream


class Bucket(ModuleComponent):
    type_token: ClassVar[str] = "ynt:storage:Bucket"

    def __init__(
        self,
        context: ModuleContext,
        upstream: Upstream,
        name: str | None = None,
        opts: pulumi.ResourceOptions | None = None,
    ):
        super().__init__(
            context=context,
            upstream=upstream,
            name=name,
            opts=opts,
        )

        # Datalake bucket (from context resources)
        self.datalake_logic_name: str = "datalake"
        self.datalake_setting: dict[str, Any] = context.get_resources(
            keys=["bucket", self.datalake_logic_name],
        )
        self.datalake_name: str = self.datalake_setting["name"]
        self.datalake_tags: dict[str, str] = self.datalake_setting.get("tags", {})
        self.datalake = oss.Bucket(
            self.datalake_name,
            bucket=self.datalake_name,
            tags=context.get_tags(
                extra=self.datalake_tags,
            ),
        )
        self.datalake_id: pulumi.Output[str] = self.datalake.id
        self.export(f"bucket/{self.datalake_logic_name}/id", self.datalake_id)
        self.export(f"bucket/{self.datalake_logic_name}/name", self.datalake_name)
        pulumi.log.info(f"Bucket '{self.datalake_logic_name}' OK")
        pulumi.log.debug(f"Bucket '{self.datalake_logic_name}' name = {self.datalake_name}")

        self.seal()
        pulumi.log.info(f"Component '{self._name}' OK.")
