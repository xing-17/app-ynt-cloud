from __future__ import annotations

import pytest

from kernel.bootstrap import (
    AlicloudBootstrap,
    Bootstrap,
    BootstrapError,
    BootstrapResult,
)
from kernel.bootstrap.tests._helpers import make_context


class TestBootstrap:
    def test_is_abstract(self):
        with pytest.raises(TypeError):
            Bootstrap(make_context())

    def test_subclass_keeps_context(self):
        class _Noop(Bootstrap):
            def ensure_state_backend(self) -> BootstrapResult:
                raise NotImplementedError

        _ctx = make_context()
        assert _Noop(_ctx).context is _ctx


class TestForContext:
    def test_alicloud_returns_alicloud_bootstrap(self):
        assert isinstance(Bootstrap.for_context(make_context()), AlicloudBootstrap)

    def test_returned_bootstrap_holds_the_context(self):
        _ctx = make_context()
        assert Bootstrap.for_context(_ctx).context is _ctx

    def test_aws_is_not_supported_yet(self):
        with pytest.raises(BootstrapError, match="not supported"):
            Bootstrap.for_context(make_context(account={"provider": "aws"}))
