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


class Outputs(Mapping[str, Any]):
    """
    Validated outputs of one module, as `{key: Pulumi input}`.

    Args:
    ----------
        value (Mapping[str, Any]):
            Returned by `build()`; raises OutputError if invalid

    Methods:
    ----------
        of (Outputs):
            e.g. `Outputs.of(build(overlay, upstream))`
        export (None):
            e.g. `outputs.export()`; `pulumi.export` for each item, or `method`
            when given as the argument to `export()`

    """

    key_pattern: ClassVar[Pattern[str]] = re.compile(r"^[a-z][a-z0-9]*(?:[_/][a-z0-9]+)*$")

    def __init__(
        self,
        value: Mapping[str, Any],
    ):
        if not isinstance(value, Mapping):
            _type_repr: str = repr(type(value))
            _msg: str = f"Outputs must be a mapping, got {_type_repr}"
            raise OutputError(_msg)

        _items: dict[str, Any] = {}
        for _key, _value in value.items():
            self._check(_key, _value)
            _items[_key] = _value
        self._items: dict[str, Any] = _items

    @classmethod
    def of(
        cls,
        value: Mapping[str, Any],
    ) -> Outputs:
        return cls(value)

    @staticmethod
    def _check(
        key: Any,
        value: Any,
    ) -> None:
        if not isinstance(key, str) or not Outputs.key_pattern.match(key):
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
