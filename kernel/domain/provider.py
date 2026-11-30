from __future__ import annotations

from enum import StrEnum


class Provider(StrEnum):
    """
    Cloud provider an account belongs to; the value is the code used in YAML.

    This repo targets Alicloud only. Another provider is a copy of this repo, not an
    addition to it, so the enum is kept for the structure and has one member.

    Attributes:
    ----------
        namespace (str):
            Pulumi config namespace of the provider, e.g. `Provider.ALICLOUD.namespace`
            is `alicloud`, so its region is read from `alicloud:region`

    """

    ALICLOUD = "alicloud"

    @property
    def namespace(self) -> str:
        return self.value
