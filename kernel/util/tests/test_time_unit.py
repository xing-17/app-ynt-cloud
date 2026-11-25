from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest

from kernel.util.time import ITime


class TestDefaultTimezone:
    def test_is_utc(self):
        assert ITime.default_timezone() == ZoneInfo("UTC")

    def test_returns_zoneinfo(self):
        assert isinstance(ITime.default_timezone(), ZoneInfo)


class TestResolveTimezone:
    def test_none_returns_default(self):
        assert ITime.resolve_timezone(None) == ITime.default_timezone()

    def test_no_argument_returns_default(self):
        assert ITime.resolve_timezone() == ITime.default_timezone()

    def test_valid_name(self):
        assert ITime.resolve_timezone("Asia/Shanghai") == ZoneInfo("Asia/Shanghai")

    def test_zoneinfo_is_passed_through(self):
        _tz = ZoneInfo("America/New_York")
        assert ITime.resolve_timezone(_tz) is _tz

    def test_invalid_name_falls_back_to_default(self):
        assert ITime.resolve_timezone("Not/AZone") == ITime.default_timezone()

    def test_empty_name_falls_back_to_default(self):
        assert ITime.resolve_timezone("") == ITime.default_timezone()

    def test_path_traversal_name_falls_back_to_default(self):
        assert ITime.resolve_timezone("../etc/passwd") == ITime.default_timezone()

    def test_strict_raises_for_unknown_name(self):
        with pytest.raises(ZoneInfoNotFoundError):
            ITime.resolve_timezone("Not/AZone", strict=True)

    def test_strict_raises_for_malformed_name(self):
        with pytest.raises(ValueError):
            ITime.resolve_timezone("../etc/passwd", strict=True)

    def test_strict_accepts_valid_name(self):
        assert ITime.resolve_timezone("Europe/London", strict=True) == ZoneInfo("Europe/London")

    def test_strict_does_not_affect_none(self):
        assert ITime.resolve_timezone(None, strict=True) == ITime.default_timezone()


class TestCurrentDatetime:
    def test_default_is_utc_aware(self):
        _now = ITime.current_datetime()
        assert _now.tzinfo == ZoneInfo("UTC")
        assert _now.utcoffset() == timedelta(0)

    def test_uses_named_timezone(self):
        _now = ITime.current_datetime("Asia/Shanghai")
        assert _now.tzinfo == ZoneInfo("Asia/Shanghai")
        assert _now.utcoffset() == timedelta(hours=8)

    def test_uses_given_zoneinfo(self):
        _tz = ZoneInfo("America/New_York")
        assert ITime.current_datetime(_tz).tzinfo is _tz

    def test_invalid_name_falls_back_to_utc(self):
        assert ITime.current_datetime("Not/AZone").tzinfo == ZoneInfo("UTC")

    def test_strict_is_forwarded(self):
        with pytest.raises(ZoneInfoNotFoundError):
            ITime.current_datetime("Not/AZone", strict=True)

    def test_is_close_to_real_now(self):
        _before = datetime.now(ZoneInfo("UTC"))
        _now = ITime.current_datetime("UTC")
        _after = datetime.now(ZoneInfo("UTC"))
        assert _before <= _now <= _after

    def test_same_instant_across_timezones(self):
        _utc = ITime.current_datetime("UTC")
        _sh = ITime.current_datetime("Asia/Shanghai")
        assert abs((_sh - _utc).total_seconds()) < 5
