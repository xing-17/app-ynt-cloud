from __future__ import annotations

import pulumi
import pytest

from kernel.runtime import StackCoord


class TestStackCoordFields:
    def test_stack_name_and_project_are_required(self):
        with pytest.raises(TypeError):
            StackCoord(
                platform="ynt",
                account="prod",
                module="network",
                organization="org",
            )  # type: ignore[call-arg]

    def test_holds_given_fields(self):
        _coord = StackCoord("ynt", "prod", "network", "org", "ynt-prod-network-stack", "network")
        assert (_coord.platform, _coord.account, _coord.module) == ("ynt", "prod", "network")
        assert (_coord.organization, _coord.stack_name) == ("org", "ynt-prod-network-stack")
        assert _coord.project == "network"

    def test_is_immutable(self):
        _coord = StackCoord("ynt", "prod", "network", "org", "s", "p")
        with pytest.raises(AttributeError):
            _coord.platform = "other"  # type: ignore[misc]

    def test_equality_by_value(self):
        assert StackCoord("a", "b", "c", "d", "s", "p") == StackCoord("a", "b", "c", "d", "s", "p")
        assert StackCoord("a", "b", "c", "d", "s", "p") != StackCoord("a", "b", "c", "d", "t", "p")


class _FakeConfig:
    def __init__(self, values: dict[str, str]):
        self._values = values

    def require(self, key: str) -> str:
        try:
            return self._values[key]
        except KeyError:
            raise pulumi.ConfigMissingError(key, False) from None


class TestFromPulumi:
    @pytest.fixture
    def runtime(self, monkeypatch):
        def _install(config: dict[str, str]):
            monkeypatch.setattr(pulumi, "Config", lambda *a, **k: _FakeConfig(config))
            monkeypatch.setattr(pulumi, "get_organization", lambda: "org")
            monkeypatch.setattr(pulumi, "get_stack", lambda: "ynt-prod-network-stack")
            monkeypatch.setattr(pulumi, "get_project", lambda: "network")

        return _install

    def test_reads_config_and_runtime(self, runtime):
        runtime({"platform": "ynt", "account": "prod"})
        assert StackCoord.from_pulumi("network") == StackCoord(
            platform="ynt",
            account="prod",
            module="network",
            organization="org",
            stack_name="ynt-prod-network-stack",
            project="network",
        )

    @pytest.mark.parametrize("missing", ["platform", "account"])
    def test_raises_when_config_key_is_missing(self, runtime, missing):
        _config = {"platform": "ynt", "account": "prod"}
        del _config[missing]
        runtime(_config)
        with pytest.raises(pulumi.ConfigMissingError):
            StackCoord.from_pulumi("network")
