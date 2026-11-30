from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BootstrapResult(BaseModel):
    """
    Outcome of a bootstrap step; holds no secrets.

    Attributes:
    ----------
        state_bucket (str):
            Name of the Pulumi state bucket
        backend_url (str):
            Pulumi backend URL for `pulumi login`
        created (bool):
            True when the bucket was created by this run, False when it already existed

    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    state_bucket: str = Field(
        ...,
        description="Name of the Pulumi state bucket",
    )
    backend_url: str = Field(
        ...,
        description="Pulumi backend URL for `pulumi login`",
    )
    created: bool = Field(
        ...,
        description="Whether the bucket was created by this run",
    )
