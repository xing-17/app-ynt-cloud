from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

import pulumi

from ._errors import UpstreamError
from .stackoutputs import StackOutputs

# Reads one output by key
# e.g. `StackReference.require_output`
Reader = Callable[[str], Any]


class UpstreamModule:
    """
    Outputs of one upstream module, read lazily by key.

    Keys cannot be listed: a stack reference only resolves names it is asked for.
    Each key is read once and cached.

    Args:
    ----------
        module (str):
            Code of the upstream module, used in error messages
        reader (Callable[[str], Any]):
            Reads one output by key
        stack (str | None):
            Fully qualified stack the reader reads, named in error messages

    Methods:
    ----------
        __getitem__ (Any):
            e.g. `upstream["network"]["vpc_main_id"]`; raises UpstreamError if the key
            is malformed or the reader fails

    """

    def __init__(
        self,
        module: str,
        reader: Reader,
        stack: str | None = None,
    ):
        self.module: str = module
        self.stack: str | None = stack
        self._reader: Reader = reader
        self._cache: dict[str, Any] = {}

    def __getitem__(
        self,
        key: str,
    ) -> Any:
        if key in self._cache:
            return self._cache[key]

        if not isinstance(key, str) or not StackOutputs.key_pattern.match(key):
            _msg: str = f"Invalid output key {key!r} for upstream module '{self.module}'"
            raise UpstreamError(_msg)

        try:
            _value: Any = self._reader(key)
        except Exception as e:
            _msg: str = f"Upstream module '{self.module}' has no readable output '{key}': {e}"
            if self.stack is not None:
                _msg += f" (stack '{self.stack}' might not be deployed)"
            raise UpstreamError(_msg) from e
        self._cache[key] = _value
        return _value


class Upstream:
    """
    Outputs of the modules a module depends on, keyed by upstream module code.

    Only declared dependencies are present, so reading anything else fails and
    forces `depends_on` to be written down.

    Args:
    ----------
        readers (Mapping[str, Callable[[str], Any]]):
            Module code to a reader of that module's outputs
        stacks (Mapping[str, str] | None):
            Module code to the stack its reader reads, named in error messages

    Methods:
    ----------
        from_stacks (Upstream):
            e.g. `Upstream.from_stacks({"network": "organization/app/pc-ac-network-stack"})`;
            values are fully qualified `<organization>/<project>/<stack>` names, where
            a DIY backend always uses the literal organization `organization`; reads
            the last deployed outputs, so upstream stacks must already be deployed
        __getitem__ (UpstreamModule):
            e.g. `upstream["network"]`; raises UpstreamError if not a dependency

    """

    def __init__(
        self,
        readers: Mapping[str, Reader],
        stacks: Mapping[str, str] | None = None,
    ):
        _stacks: Mapping[str, str] = stacks or {}
        self._modules: dict[str, UpstreamModule] = {}
        for _code, _reader in readers.items():
            self._modules[_code] = UpstreamModule(
                module=_code,
                reader=_reader,
                stack=_stacks.get(_code),
            )

    @classmethod
    def from_stacks(
        cls,
        stacks: Mapping[str, str],
    ) -> Upstream:
        _readers: dict[str, Reader] = {}
        for _code, _name in stacks.items():
            # `require_output` fails at deployment time on a missing output
            _readers[_code] = pulumi.StackReference(_name).require_output
        return cls(_readers, stacks)

    @property
    def modules(self) -> Iterable[str]:
        return tuple(self._modules)

    def __contains__(
        self,
        module: object,
    ) -> bool:
        return module in self._modules

    def __getitem__(
        self,
        module: str,
    ) -> UpstreamModule:
        try:
            return self._modules[module]
        except KeyError:
            _msg: str = (
                f"Module '{module}' is not an upstream dependency; "
                f"available module names: {sorted(self._modules)}"
            )
            raise UpstreamError(_msg) from None
