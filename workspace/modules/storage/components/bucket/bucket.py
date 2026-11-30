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
        self.data_logic_name: str = "data"
        self.data_setting: dict[str, Any] = context.get_resources(
            keys=["bucket", self.data_logic_name],
        )
        self.data_name: str = self.data_setting["name"]
        self.data_tags: dict[str, str] = self.data_setting.get("tags", {})
        self.data = oss.Bucket(
            self.data_name,
            bucket=self.data_name,
            tags=context.get_tags(
                extra=self.data_tags,
            ),
            opts=self.child_opts,
        )
        self.data_id: pulumi.Output[str] = self.data.id
        self.export(f"bucket/{self.data_logic_name}/id", self.data_id)
        self.export(f"bucket/{self.data_logic_name}/name", self.data_name)
        pulumi.log.info(f"Bucket '{self.data_logic_name}' OK")
        pulumi.log.debug(f"Bucket '{self.data_logic_name}' name = {self.data_name}")

        self.seal()
        pulumi.log.info(f"Component '{self._name}' OK.")
