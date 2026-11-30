from __future__ import annotations

import pytest

from kernel.bootstrap import BootstrapError


class TestBootstrapError:
    def test_is_plain_exception(self):
        assert issubclass(BootstrapError, Exception)
        assert not issubclass(BootstrapError, KeyError)

    def test_keeps_message(self):
        with pytest.raises(BootstrapError, match="boom"):
            raise BootstrapError("boom")

    def test_keeps_cause_when_chained(self):
        _cause = ValueError("root")
        try:
            raise BootstrapError("wrapped") from _cause
        except BootstrapError as e:
            assert e.__cause__ is _cause
