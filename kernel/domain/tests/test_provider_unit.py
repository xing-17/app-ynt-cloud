from __future__ import annotations

import pytest

from kernel.domain import Provider


class TestProvider:
    @pytest.mark.parametrize(
        ("member", "value"),
        [(Provider.ALICLOUD, "alicloud"), (Provider.AWS, "aws")],
    )
    def test_value_and_namespace(self, member, value):
        assert member.value == value
        assert member.namespace == value

    def test_constructs_from_yaml_code(self):
        assert Provider("aws") is Provider.AWS

    def test_unknown_code_raises(self):
        with pytest.raises(ValueError):
            Provider("gcp")

    def test_is_str_comparable(self):
        assert Provider.AWS == "aws"
