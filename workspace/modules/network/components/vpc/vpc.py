from __future__ import annotations

from typing import Any, ClassVar

import pulumi
from pulumi_alicloud import ecs, vpc

from kernel.runtime import ModuleComponent
from kernel.runtime.modulecontext import ModuleContext
from kernel.runtime.upstream import Upstream


class Vpc(ModuleComponent):
    type_token: ClassVar[str] = "ynt:network:Vpc"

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

        # Main VPC (from context resources)
        self.main_vpc_logic_name: str = "main"
        self.main_vpc_setting: dict[str, Any] = context.get_resources(
            keys=["vpc", self.main_vpc_logic_name],
        )
        self.main_vpc_name: str = self.main_vpc_setting["name"]
        self.main_vpc_cidr: str = self.main_vpc_setting["cidr"]
        self.main_vpc_tags: dict[str, str] = self.main_vpc_setting.get("tags", {})
        self.main_vpc = vpc.Network(
            self.main_vpc_name,
            vpc_name=self.main_vpc_name,
            cidr_block=self.main_vpc_cidr,
            tags=context.get_tags(
                extra=self.main_vpc_tags,
            ),
            opts=self.child_opts,
        )
        self.main_vpc_id: pulumi.Output[str] = self.main_vpc.id
        self.export(f"vpc/{self.main_vpc_logic_name}/id", self.main_vpc_id)
        self.export(f"vpc/{self.main_vpc_logic_name}/name", self.main_vpc_name)
        self.export(f"vpc/{self.main_vpc_logic_name}/cidr", self.main_vpc_cidr)
        pulumi.log.info(f"VPC '{self.main_vpc_logic_name}' OK")
        pulumi.log.debug(f"VPC '{self.main_vpc_logic_name}' name = {self.main_vpc_name}")
        pulumi.log.debug(f"VPC '{self.main_vpc_logic_name}' cidr = {self.main_vpc_cidr}")

        # Main VSwitch (from context settings)
        self.main_vswitch_logic_name: str = "main"
        self.main_vswitch_setting: dict[str, Any] = context.get_resources(
            keys=["vswitch", self.main_vswitch_logic_name],
        )
        self.main_vswitch_name: str = self.main_vswitch_setting["name"]
        self.main_vswitch_cidr: str = self.main_vswitch_setting["cidr"]
        self.main_vswitch_zone_id: str = self.main_vswitch_setting["zone_id"]
        self.main_vswitch_tags: dict[str, str] = self.main_vswitch_setting.get("tags", {})
        self.main_vswitch = vpc.Switch(
            self.main_vswitch_name,
            vpc_id=self.main_vpc_id,
            vswitch_name=self.main_vswitch_name,
            cidr_block=self.main_vswitch_cidr,
            zone_id=self.main_vswitch_zone_id,
            tags=context.get_tags(
                extra=self.main_vswitch_tags,
            ),
            opts=self.child_opts,
        )
        self.main_vswitch_id: pulumi.Output[str] = self.main_vswitch.id
        self.export(f"vswitch/{self.main_vswitch_logic_name}/id", self.main_vswitch_id)
        self.export(f"vswitch/{self.main_vswitch_logic_name}/name", self.main_vswitch_name)
        self.export(f"vswitch/{self.main_vswitch_logic_name}/cidr", self.main_vswitch_cidr)
        self.export(f"vswitch/{self.main_vswitch_logic_name}/zone_id", self.main_vswitch_zone_id)
        pulumi.log.info(f"VSwitch {self.main_vswitch_logic_name} OK")
        pulumi.log.debug(f"VSwitch {self.main_vswitch_logic_name} name = {self.main_vswitch_name}")
        pulumi.log.debug(f"VSwitch {self.main_vswitch_logic_name} cidr = {self.main_vswitch_cidr}")
        pulumi.log.debug(
            f"VSwitch {self.main_vswitch_logic_name} zone_id = {self.main_vswitch_zone_id}"
        )

        # Main Security Group (from VPC settings)
        self.main_sg_logic_name: str = "main"
        self.main_sg_setting: dict = context.get_resources(
            keys=["security_group", self.main_sg_logic_name],
        )
        self.main_sg_name: str = self.main_sg_setting["name"]
        self.main_sg_tags: dict[str, str] = self.main_sg_setting.get("tags", {})
        self.main_sg = ecs.SecurityGroup(
            self.main_sg_name,
            vpc_id=self.main_vpc_id,
            security_group_name=self.main_sg_name,
            tags=context.get_tags(
                extra=self.main_sg_tags,
            ),
            opts=self.child_opts,
        )
        self.main_sg_id: pulumi.Output[str] = self.main_sg.id
        self.export(f"security_group/{self.main_sg_logic_name}/id", self.main_sg_id)
        self.export(f"security_group/{self.main_sg_logic_name}/name", self.main_sg_name)
        pulumi.log.info(f"Security Group {self.main_sg_logic_name} OK")
        pulumi.log.debug(f"Security Group {self.main_sg_logic_name} name = {self.main_sg_name}")

        self.seal()
        pulumi.log.info(f"Component '{self._name}' OK.")
