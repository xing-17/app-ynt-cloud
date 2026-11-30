from __future__ import annotations

import os

import pytest
from omegaconf.errors import ConfigAttributeError, ConfigKeyError, ReadonlyConfigError

from kernel.domain import Account, Module, Platform, Provider
from kernel.package import PackageStore
from kernel.runtime import ModuleContext


def _overlay(
    platform: dict | None = None,
    account: dict | None = None,
    module: dict | None = None,
):
    _account = {
        "name": "a",
        "code": "ac",
        "provider": "alicloud",
        "account": "1",
        "region": "cn-shanghai",
        **(account or {}),
    }
    return ModuleContext(
        platform=Platform(name="p", code="pc", **(platform or {})),
        account=Account(**_account),
        module=Module(name="m", code="mc", **(module or {})),
    )


class TestModuleContextObjects:
    def test_exposes_objects_by_attribute(self):
        overlay = _overlay()
        assert overlay.platform.code == "pc"
        assert overlay.account.name == "a"
        assert overlay.module.name == "m"

    def test_exposes_identifiers(self):
        overlay = _overlay()
        assert overlay.account_id == "1"
        assert overlay.region == "cn-shanghai"
        assert overlay.stack == "pc-ac-mc-stack"

    def test_platform_account_and_region_take_priority(self):
        overlay = _overlay(platform={"account": "9", "region": "cn-beijing"})
        assert overlay.account_id == "9"
        assert overlay.region == "cn-beijing"

    def test_platform_overrides_are_independent(self):
        overlay = _overlay(platform={"region": "cn-beijing"})
        assert overlay.account_id == "1"
        assert overlay.region == "cn-beijing"

    def test_exposes_provider_of_the_account(self):
        assert _overlay().provider is Provider.ALICLOUD
        assert _overlay(account={"provider": "aws"}).provider is Provider.AWS


class TestModuleContextPackages:
    def test_exposes_the_given_store(self, tmp_path):
        store = PackageStore(tmp_path / "packages")
        overlay = ModuleContext(
            platform=Platform(code="pc"),
            account=Account(code="ac", provider="alicloud", account="1", region="r"),
            module=Module(code="mc"),
            packages=store,
        )
        assert overlay.packages is store

    def test_raises_without_a_store(self):
        with pytest.raises(RuntimeError):
            _overlay().packages


class TestModuleContextQualifiedStack:
    def test_project_is_the_module_code(self):
        assert _overlay().project == "mc"

    def test_joins_organization_project_and_stack(self):
        assert _overlay().qualified_stack("organization") == "organization/mc/pc-ac-mc-stack"

    def test_organization_is_taken_as_given(self):
        assert _overlay().qualified_stack("my-org").startswith("my-org/")


class TestModuleContextTags:
    def test_tags_merge_with_later_layer_winning(self):
        overlay = _overlay(
            platform={"tags": {"a": "p", "b": "p"}},
            account={"tags": {"b": "a", "c": "a"}},
            module={"tags": {"c": "m"}},
        )
        assert overlay.tags == {"a": "p", "b": "a", "c": "m"}

    def test_tags_do_not_mutate_source_objects(self):
        overlay = _overlay(platform={"tags": {"a": "p"}}, module={"tags": {"b": "m"}})
        assert overlay.platform.tags == {"a": "p"}
        assert overlay.module.tags == {"b": "m"}

    def test_tags_are_read_only(self):
        overlay = _overlay(platform={"tags": {"a": "p"}})
        with pytest.raises(ReadonlyConfigError):
            overlay.tags.a = "x"


class TestModuleContextGetTags:
    def test_returns_plain_merged_dict(self):
        overlay = _overlay(
            platform={"tags": {"a": "p", "b": "p"}},
            module={"tags": {"b": "m"}},
        )
        _tags = overlay.get_tags()
        assert type(_tags) is dict
        assert _tags == {"a": "p", "b": "m"}

    def test_empty_by_default(self):
        assert _overlay().get_tags() == {}

    def test_result_is_writable_and_detached(self):
        overlay = _overlay(platform={"tags": {"a": "p"}})
        _tags = overlay.get_tags()
        _tags["extra"] = "x"
        assert overlay.tags == {"a": "p"}


class TestModuleContextResources:
    def test_supports_item_and_attribute_access(self):
        overlay = _overlay(account={"resources": {"bucket": {"datalake": {"name": "x"}}}})
        assert overlay.resources["bucket"]["datalake"]["name"] == "x"
        assert overlay.resources.bucket.datalake.name == "x"

    def test_nested_mappings_are_merged_deeply(self):
        overlay = _overlay(
            account={"resources": {"bucket": {"a": {"name": "a"}, "b": {"name": "b"}}}},
            module={"resources": {"bucket": {"b": {"name": "B"}, "c": {"name": "c"}}}},
        )
        assert overlay.resources.bucket.a.name == "a"
        assert overlay.resources.bucket.b.name == "B"
        assert overlay.resources.bucket.c.name == "c"

    def test_missing_key_raises(self):
        overlay = _overlay()
        with pytest.raises(ConfigAttributeError):
            overlay.resources.bucket
        with pytest.raises(ConfigKeyError):
            overlay.resources["bucket"]

    def test_resources_are_read_only(self):
        overlay = _overlay(account={"resources": {"bucket": {"name": "x"}}})
        with pytest.raises(ReadonlyConfigError):
            overlay.resources.bucket.name = "y"


class TestModuleContextGetResources:
    _RESOURCES = {
        "bucket": {"datalake": {"name": "x"}},
        "vpc": {"main": {"cidr": "10.0.0.0/16"}},
    }

    def test_returns_all_as_plain_dict(self):
        overlay = _overlay(account={"resources": self._RESOURCES})
        _resources = overlay.get_resources()
        assert type(_resources) is dict
        assert type(_resources["bucket"]["datalake"]) is dict
        assert _resources == self._RESOURCES

    def test_keys_walk_nested_path(self):
        overlay = _overlay(account={"resources": self._RESOURCES})
        _vpc = overlay.get_resources(keys=["vpc"])
        assert type(_vpc["main"]) is dict
        assert _vpc == self._RESOURCES["vpc"]
        assert overlay.get_resources(keys=["vpc", "main"]) == {"cidr": "10.0.0.0/16"}
        assert overlay.get_resources(keys=["vpc", "main", "cidr"]) == "10.0.0.0/16"

    def test_empty_keys_returns_all(self):
        overlay = _overlay(account={"resources": self._RESOURCES})
        assert overlay.get_resources(keys=[]) == self._RESOURCES

    def test_missing_key_raises(self):
        overlay = _overlay(account={"resources": self._RESOURCES})
        with pytest.raises(ConfigKeyError):
            overlay.get_resources(keys=["vpc", "missing"])

    def test_reflects_merged_layers(self):
        overlay = _overlay(
            account={"resources": {"bucket": {"a": {"name": "a"}}}},
            module={"resources": {"bucket": {"a": {"name": "A"}}}},
        )
        assert overlay.get_resources() == {"bucket": {"a": {"name": "A"}}}

    def test_result_is_writable_and_detached(self):
        overlay = _overlay(account={"resources": self._RESOURCES})
        _resources = overlay.get_resources()
        _resources["bucket"]["datalake"]["name"] = "changed"
        assert overlay.resources.bucket.datalake.name == "x"


class TestModuleContextToMapping:
    def test_returns_plain_dict(self):
        overlay = _overlay(
            platform={"tags": {"t": "p"}},
            account={"resources": {"bucket": {"name": "x"}}},
        )
        assert overlay.to_mapping() == {
            "platform": "pc",
            "account": "ac",
            "module": "mc",
            "account_id": "1",
            "region": "cn-shanghai",
            "stack": "pc-ac-mc-stack",
            "resources": {"bucket": {"name": "x"}},
            "tags": {"t": "p"},
        }


def _with_dotenv(overlay_kwargs: dict[str, dict[str, str]]):
    _platform = Platform(name="p", code="pc")
    _account = Account(name="a", code="ac", provider="alicloud", account="1", region="cn-shanghai")
    _module = Module(name="m", code="mc")
    _platform._dotenv = overlay_kwargs.get("platform", {})
    _account._dotenv = overlay_kwargs.get("account", {})
    _module._dotenv = overlay_kwargs.get("module", {})
    return ModuleContext(platform=_platform, account=_account, module=_module)


class TestModuleContextDotenv:
    def test_merges_with_later_layer_winning(self):
        overlay = _with_dotenv(
            {
                "platform": {"A": "p", "B": "p"},
                "account": {"B": "a", "C": "a"},
                "module": {"C": "m"},
            }
        )
        assert overlay.dotenv == {"A": "p", "B": "a", "C": "m"}

    def test_empty_by_default(self):
        assert _overlay().dotenv == {}

    def test_returns_a_copy(self):
        overlay = _with_dotenv({"account": {"A": "1"}})
        overlay.dotenv["A"] = "x"
        assert overlay.dotenv == {"A": "1"}

    def test_is_excluded_from_to_mapping(self):
        overlay = _with_dotenv({"account": {"SECRET": "s"}})
        assert "SECRET" not in str(overlay.to_mapping())


class TestModuleContextInject:
    _KEY = "YNT_TEST_MODULECONTEXT_KEY"

    @pytest.fixture(autouse=True)
    def _clean(self, monkeypatch):
        monkeypatch.setenv(self._KEY, "")
        monkeypatch.delenv(self._KEY)

    def test_sets_process_environment(self):
        _with_dotenv({"account": {self._KEY: "v"}}).inject()
        assert os.environ[self._KEY] == "v"

    def test_overrides_existing_by_default(self, monkeypatch):
        monkeypatch.setenv(self._KEY, "old")
        _with_dotenv({"account": {self._KEY: "new"}}).inject()
        assert os.environ[self._KEY] == "new"

    def test_overwrite_false_keeps_existing(self, monkeypatch):
        monkeypatch.setenv(self._KEY, "old")
        _with_dotenv({"account": {self._KEY: "new"}}).inject(overwrite=False)
        assert os.environ[self._KEY] == "old"

    def test_construction_does_not_inject(self):
        _with_dotenv({"account": {self._KEY: "v"}})
        assert self._KEY not in os.environ
