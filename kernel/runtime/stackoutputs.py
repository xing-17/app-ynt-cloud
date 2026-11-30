from __future__ import annotations

import re
from typing import (
    Any,
    Callable,
    ClassVar,
    Iterator,
    Mapping,
    Pattern,
)

import pulumi

from ._errors import OutputError


class StackOutputs(Mapping[str, Any]):
    """
    Validated outputs of one module, as `{key: Pulumi input}`.

    Keys are lowercase words joined by `_`, `-` or `/`, e.g. `vpc/main/id`. Values are plain
    values or Pulumi `Output`s; `None`, empty strings and whole resources are rejected.
    Secrets must be passed as `Output.secret(...)`.

    Args:
    ----------
        value (Mapping[str, Any]):
            Returned by `build()`; raises OutputError if invalid

    Methods:
    ----------
        of (StackOutputs):
            e.g. `StackOutputs.of(build(context, upstream))`
        export (None):
            e.g. `outputs.export()`; `pulumi.export` for each item, or `method`
            when given

    """

    key_pattern: ClassVar[Pattern[str]] = re.compile(r"^[a-z][a-z0-9]*(?:[_/-][a-z0-9]+)*$")

    def __init__(
        self,
        value: Mapping[str, Any],
    ):
        if not isinstance(value, Mapping):
            _type_repr: str = repr(type(value))
            _msg: str = f"StackOutputs must be a mapping, got {_type_repr}"
            raise OutputError(_msg)

        _items: dict[str, Any] = {}
        for _key, _value in value.items():
            self._check(_key, _value)
            _items[_key] = _value
        self._items: dict[str, Any] = _items

    @classmethod
    def of(
        cls,
        value: Mapping[str, Any] | None = None,
    ) -> StackOutputs:
        return cls(value or {})

    @staticmethod
    def _check(
        key: Any,
        value: Any,
    ) -> None:
        if not isinstance(key, str) or not StackOutputs.key_pattern.match(key):
            _msg: str = f"Invalid output key {key!r}: expected something like 'vpc/some_name/id'"
            raise OutputError(_msg)
        if value is None or value == "":
            _msg: str = f"Output '{key}' can not be empty or None"
            raise OutputError(_msg)
        if isinstance(value, pulumi.Resource):
            _msg: str = f"Output '{key}' does not accept resource object"
            raise OutputError(_msg)

    def export(
        self,
        method: Callable[[str, Any], None] | None = None,
    ) -> None:
        _method: Callable[[str, Any], None] = method or pulumi.export
        for _key, _value in self._items.items():
            _method(_key, _value)

    def __getitem__(
        self,
        key: str,
    ) -> Any:
        return self._items[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)
