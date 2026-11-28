from __future__ import annotations

import pulumi
import pytest

from kernel.runtime import OutputError, Outputs


class TestOutputsValidation:
    def test_accepts_plain_values(self):
        outputs = Outputs.of({"vpc_main_id": "vpc-1", "port_count": 2, "cidrs": ["a", "b"]})
        assert dict(outputs) == {"vpc_main_id": "vpc-1", "port_count": 2, "cidrs": ["a", "b"]}

    def test_accepts_pulumi_output(self):
        _output = pulumi.Output.__new__(pulumi.Output)  # skips the event loop a real Output needs
        assert Outputs.of({"vpc/main/id": _output})["vpc/main/id"] is _output

    def test_empty_is_valid(self):
        assert len(Outputs.of({})) == 0

    @pytest.mark.parametrize("key", ["vpc/id", "vpc/main/id", "vpc/main_az/id", "vpc_main/id"])
    def test_accepts_slash_separated_key(self, key):
        assert dict(Outputs.of({key: "x"})) == {key: "x"}

    @pytest.mark.parametrize(
        "key",
        ["", "VpcId", "vpc-id", "vpc.id", "vpc:id", "1vpc", "_vpc", "vpc id", "/vpc", "vpc/", "vpc//id", "vpc/_id", "vpc_/id"],
    )
    def test_rejects_malformed_key(self, key):
        with pytest.raises(OutputError, match="Invalid output key"):
            Outputs.of({key: "x"})

    def test_rejects_non_string_key(self):
        with pytest.raises(OutputError, match="Invalid output key"):
            Outputs.of({1: "x"})

    def test_rejects_none_value(self):
        with pytest.raises(OutputError, match="Output 'vpc/id' can not be empty or None"):
            Outputs.of({"vpc/id": None})

    def test_rejects_resource_value(self):
        _resource = pulumi.CustomResource.__new__(pulumi.CustomResource)
        with pytest.raises(OutputError, match="Output 'vpc' does not accept resource object"):
            Outputs.of({"vpc": _resource})

    def test_rejects_non_mapping(self):
        with pytest.raises(OutputError, match="must be a mapping"):
            Outputs.of([("vpc_id", "x")])

    def test_is_a_value_error(self):
        with pytest.raises(ValueError):
            Outputs.of({"BAD": "x"})


class TestOutputsMapping:
    def test_behaves_as_read_only_mapping(self):
        outputs = Outputs.of({"a": 1, "b": 2})
        assert outputs["a"] == 1
        assert list(outputs) == ["a", "b"]
        assert len(outputs) == 2
        assert "a" in outputs
        with pytest.raises(TypeError):
            outputs["c"] = 3

    def test_does_not_follow_later_changes_to_the_source(self):
        _data = {"a": 1}
        outputs = Outputs.of(_data)
        _data["b"] = 2
        assert dict(outputs) == {"a": 1}


class TestOutputsExport:
    def test_exports_each_item_in_order(self):
        _calls: list[tuple[str, object]] = []
        Outputs.of({"a": 1, "b": 2}).export(method=lambda k, v: _calls.append((k, v)))
        assert _calls == [("a", 1), ("b", 2)]

    def test_defaults_to_pulumi_export(self, monkeypatch):
        _calls: list[tuple[str, object]] = []
        monkeypatch.setattr(pulumi, "export", lambda k, v: _calls.append((k, v)))
        Outputs.of({"a": 1}).export()
        assert _calls == [("a", 1)]

    def test_empty_exports_nothing(self):
        _calls: list[tuple[str, object]] = []
        Outputs.of({}).export(method=lambda k, v: _calls.append((k, v)))
        assert _calls == []
