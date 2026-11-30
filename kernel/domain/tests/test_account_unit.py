from __future__ import annotations

import pytest
from pydantic import ValidationError

from kernel.domain import Account, Provider


def _account(**kwargs) -> Account:
    _data = {
        "name": "n",
        "code": "c",
        "provider": "alicloud",
        "account": "1234",
        "region": "cn-hangzhou",
    }
    _data.update(kwargs)
    return Account(**_data)


class TestAccountFields:
    def test_kind_is_account(self):
        assert Account.kind == "account"

    @pytest.mark.parametrize("missing", ["provider", "account", "region"])
    def test_missing_required_field_raises(self, missing):
        data = {"name": "n", "code": "c", "provider": "alicloud", "account": "1234", "region": "r"}
        data.pop(missing)
        with pytest.raises(ValidationError):
            Account(**data)

    def test_provider_is_parsed_from_its_code(self):
        assert _account(provider="alicloud").provider is Provider.ALICLOUD

    @pytest.mark.parametrize("provider", ["nope", "aws"])
    def test_unknown_provider_raises(self, provider):
        with pytest.raises(ValidationError):
            _account(provider=provider)

    def test_bootstrap_defaults_to_empty_and_is_not_shared(self):
        assert _account().bootstrap == {}
        assert _account().bootstrap is not _account().bootstrap

    def test_bootstrap_accepts_a_mapping(self):
        assert _account(bootstrap={"state_bucket": "b"}).bootstrap == {"state_bucket": "b"}


class TestAccountHeadline:
    def test_headline_is_account_and_code(self):
        assert _account().headline == "1234 c"

    def test_headline_appends_alias_when_set(self):
        assert _account(alias="prod").headline == "1234 c (prod)"

    def test_headline_follows_assignment(self):
        obj = _account()
        obj.alias = "dev"
        assert obj.headline == "1234 c (dev)"


class TestAccountFromYaml:
    def test_from_yaml_builds_account(self, tmp_path):
        path = tmp_path / "account.yml"
        path.write_text(
            "account:\n  name: n\n  code: c\n  provider: alicloud\n  account: '1234'\n  region: r\n"
        )
        obj = Account.from_yaml(path)
        assert obj.provider is Provider.ALICLOUD
        assert obj.account == "1234"
        assert obj.region == "r"
