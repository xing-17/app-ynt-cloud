from __future__ import annotations

from abc import ABC, abstractmethod

from kernel.domain import Provider

from ._errors import BootstrapError
from .context import BootstrapContext
from .result import BootstrapResult


class Bootstrap(ABC):
    """
    Account-level bootstrap of one provider; every step is idempotent.

    Args:
    ----------
        context (BootstrapContext):
            Account being bootstrapped

    Methods:
    ----------
        for_context (Bootstrap):
            e.g. `Bootstrap.for_context(context)`; the implementation of
            `context.provider`; raises BootstrapError if it is not supported yet
        ensure_state_backend (BootstrapResult):
            Create the private, versioned bucket holding Pulumi state if it is missing

    Attributes:
    ----------
        backend_url (str):
            Pulumi backend URL of the state bucket; makes no request
        backend_env (dict[str, str]):
            Environment for one Pulumi process to reach the backend, i.e. `PULUMI_BACKEND_URL`
            and the credentials; raises BootstrapError if a credential is missing

    """

    def __init__(
        self,
        context: BootstrapContext,
    ):
        self.context: BootstrapContext = context

    @classmethod
    def for_context(
        cls,
        context: BootstrapContext,
    ) -> Bootstrap:
        if context.provider is Provider.ALICLOUD:
            # Imported here since the
            # implementation subclasses this module
            from .alicloud import AlicloudBootstrap

            return AlicloudBootstrap(context)
        _msg: str = f"Bootstrap is not supported for provider '{context.provider}'"
        raise BootstrapError(_msg)

    @property
    @abstractmethod
    def backend_url(self) -> str: ...

    @property
    @abstractmethod
    def backend_env(self) -> dict[str, str]: ...

    @abstractmethod
    def ensure_state_backend(self) -> BootstrapResult: ...
