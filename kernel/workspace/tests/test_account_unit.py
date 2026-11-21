from __future__ import annotations

import pytest
from pydantic import ValidationError

from kernel.workspace import Account


def _account(**kwargs) -> Account:
    _data = {"name": "n", "code": "c", "account": "1234", "region": "cn-hangzhou"}
    _data.update(kwargs)
    return Account(**_data)


class TestAccountFields:
    def test_kind_is_account(self):
        assert Account.kind == "account"

    @pytest.mark.parametrize("missing", ["account", "region"])
    def test_missing_required_field_raises(self, missing):
        data = {"name": "n", "code": "c", "account": "1234", "region": "r"}
        data.pop(missing)
        with pytest.raises(ValidationError):
            Account(**data)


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
        path.write_text("account:\n  name: n\n  code: c\n  account: '1234'\n  region: r\n")
        obj = Account.from_yaml(path)
        assert obj.account == "1234"
        assert obj.region == "r"
