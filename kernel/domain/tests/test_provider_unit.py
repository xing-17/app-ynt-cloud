from __future__ import annotations

import pytest

from kernel.domain import Provider


class TestProvider:
    def test_value_and_namespace(self):
        assert Provider.ALICLOUD.value == "alicloud"
        assert Provider.ALICLOUD.namespace == "alicloud"

    def test_constructs_from_yaml_code(self):
        assert Provider("alicloud") is Provider.ALICLOUD

    @pytest.mark.parametrize("code", ["aws", "gcp"])
    def test_other_providers_are_rejected(self, code):
        with pytest.raises(ValueError):
            Provider(code)

    def test_is_str_comparable(self):
        assert Provider.ALICLOUD == "alicloud"
