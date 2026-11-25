from __future__ import annotations

import os


class IEnviron:
    """
    Environment variable helpers: thin wrappers around `os.environ`.

    `set` mutates the process-wide environment (visible to every thread and to
    child processes started afterwards); to pass extra variables to a single
    child process only, merge them into a copy from `to_mapping` instead.

    Methods:
    ----------
        get (str | None):
            e.g. `IEnviron.get("HOME", "/tmp")`; returns `default` (None unless
            given) if the variable is not set
        set (None):
            e.g. `IEnviron.set("MODE", "dev")`; overwrites an existing value
        to_mapping (dict[str, str]):
            e.g. `{**IEnviron.to_mapping(), "MODE": "dev"}`; returns a snapshot
            copy, so mutating it does not affect the process environment

    """

    @staticmethod
    def get(
        key: str,
        default: str | None = None,
    ) -> str | None:
        return os.environ.get(key, default)

    @staticmethod
    def require(
        key: str,
        strict: bool = True,
    ) -> bool:
        try:
            _value: str = os.environ[key]
            return bool(_value)
        except KeyError:
            if strict:
                _msg: str = f"Missing required env var: {key}"
                raise RuntimeError(_msg) from None
            return False

    @staticmethod
    def set(
        key: str,
        value: str,
        overwrite: bool = True,
    ) -> None:
        if overwrite or key not in os.environ:
            os.environ[key] = value

    @staticmethod
    def to_mapping() -> dict[str, str]:
        return dict(os.environ)
