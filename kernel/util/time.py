from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ITime:
    """
    Time helpers: timezone resolution and timezone-aware "now".

    A timezone argument can be an IANA name (`"Asia/Shanghai"`), a `ZoneInfo`,
    or None (UTC). An invalid name falls back to UTC unless `strict=True`.

    Methods:
    ----------
        default_timezone (ZoneInfo):
            e.g. `ITime.default_timezone()`; always UTC
        resolve_timezone (ZoneInfo):
            e.g. `ITime.resolve_timezone("Asia/Shanghai", strict=True)`;
            `strict=True` raises `ZoneInfoNotFoundError` / `ValueError` for an
            invalid name instead of falling back to UTC
        current_datetime (datetime):
            e.g. `ITime.current_datetime("UTC", strict=True)`; timezone-aware
            "now" in the resolved timezone

    """

    @staticmethod
    def default_timezone() -> ZoneInfo:
        return ZoneInfo("UTC")

    @staticmethod
    def resolve_timezone(
        timezone: str | ZoneInfo | None = None,
        strict: bool = False,
    ) -> ZoneInfo:
        if timezone is None:
            return ITime.default_timezone()
        if isinstance(timezone, str):
            try:
                return ZoneInfo(timezone)
            except (ZoneInfoNotFoundError, ValueError):
                if strict:
                    raise
                return ITime.default_timezone()
        return timezone

    @staticmethod
    def current_datetime(
        timezone: str | ZoneInfo | None = None,
        strict: bool = False,
    ) -> datetime:
        _tz: ZoneInfo = ITime.resolve_timezone(timezone, strict=strict)
        return datetime.now(_tz)
