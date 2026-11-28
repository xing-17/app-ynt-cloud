from __future__ import annotations

import pulumi
import pytest

from kernel.runtime import Upstream, UpstreamError, UpstreamModule


class TestUpstreamModule:
    def test_reads_by_key(self):
        module = UpstreamModule("network", lambda key: f"value-of-{key}")
        assert module["vpc_main_id"] == "value-of-vpc_main_id"

    def test_reads_each_key_once(self):
        _calls: list[str] = []

        def _reader(key: str) -> str:
            _calls.append(key)
            return "v"

        module = UpstreamModule("network", _reader)
        module["vpc_main_id"]
        module["vpc_main_id"]
        assert _calls == ["vpc_main_id"]

    def test_malformed_key_does_not_reach_the_reader(self):
        _calls: list[str] = []
        module = UpstreamModule("network", _calls.append)
        with pytest.raises(UpstreamError, match="Invalid output key"):
            module["VpcId"]
        assert _calls == []

    def test_reader_failure_names_module_and_key(self):
        def _reader(key: str):
            raise RuntimeError("no such output")

        module = UpstreamModule("network", _reader)
        with pytest.raises(UpstreamError, match="'network'.*'vpc_main_id'.*no such output"):
            module["vpc_main_id"]

    def test_failed_read_is_not_cached(self):
        _results = iter([RuntimeError("boom"), "ok"])

        def _reader(key: str):
            _next = next(_results)
            if isinstance(_next, Exception):
                raise _next
            return _next

        module = UpstreamModule("network", _reader)
        with pytest.raises(UpstreamError):
            module["vpc_main_id"]
        assert module["vpc_main_id"] == "ok"


class TestUpstream:
    def test_exposes_declared_modules_only(self):
        upstream = Upstream({"network": lambda k: k, "storage": lambda k: k})
        assert upstream.modules == ("network", "storage")
        assert "network" in upstream
        assert "compute" not in upstream

    def test_reads_through_module_then_key(self):
        upstream = Upstream({"network": lambda key: f"net-{key}"})
        assert upstream["network"]["vpc_main_id"] == "net-vpc_main_id"

    def test_modules_are_isolated(self):
        upstream = Upstream({"a": lambda k: f"a-{k}", "b": lambda k: f"b-{k}"})
        assert upstream["a"]["x"] == "a-x"
        assert upstream["b"]["x"] == "b-x"

    def test_undeclared_module_lists_available(self):
        upstream = Upstream({"network": lambda k: k})
        with pytest.raises(UpstreamError, match="'compute' is not an upstream dependency.*network"):
            upstream["compute"]

    def test_empty_has_no_modules(self):
        upstream = Upstream({})
        assert upstream.modules == ()
        with pytest.raises(UpstreamError):
            upstream["network"]

    def test_is_a_key_error(self):
        with pytest.raises(KeyError):
            Upstream({})["network"]


class TestUpstreamFromStacks:
    class _FakeReference:
        created: list[str] = []

        def __init__(self, name: str):
            type(self).created.append(name)
            self.name = name

        def require_output(self, key: str) -> str:
            return f"{self.name}:{key}"

    @pytest.fixture(autouse=True)
    def _patch(self, monkeypatch):
        self._FakeReference.created = []
        monkeypatch.setattr(pulumi, "StackReference", self._FakeReference)

    def test_builds_one_reference_per_module(self):
        Upstream.from_stacks(
            {
                "network": "organization/app/pc-ac-network-stack",
                "storage": "organization/app/pc-ac-storage-stack",
            }
        )
        assert self._FakeReference.created == [
            "organization/app/pc-ac-network-stack",
            "organization/app/pc-ac-storage-stack",
        ]

    def test_reads_with_require_output(self):
        upstream = Upstream.from_stacks({"network": "organization/app/pc-ac-network-stack"})
        assert (
            upstream["network"]["vpc_main_id"] == "organization/app/pc-ac-network-stack:vpc_main_id"
        )

    def test_empty_creates_no_reference(self):
        assert Upstream.from_stacks({}).modules == ()
        assert self._FakeReference.created == []
