from __future__ import annotations

from enum import StrEnum


class Provider(StrEnum):
    """
    Cloud provider an account belongs to; the value is the code used in YAML.

    Attributes:
    ----------
        namespace (str):
            Pulumi config namespace of the provider, e.g. `Provider.AWS.namespace`
            is `aws`, so its region is read from `aws:region`

    """

    ALICLOUD = "alicloud"
    AWS = "aws"

    @property
    def namespace(self) -> str:
        return self.value
