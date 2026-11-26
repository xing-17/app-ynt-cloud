from __future__ import annotations

import pytest
from omegaconf.errors import ConfigAttributeError, ConfigKeyError, ReadonlyConfigError

from kernel.domain import Account, Module, Platform
from kernel.workspace import Overlay


def _overlay(platform: dict | None = None, account: dict | None = None, module: dict | None = None):
    return Overlay(
        platform=Platform(name="p", code="pc", **(platform or {})),
        account=Account(name="a", code="ac", account="1", region="cn-shanghai", **(account or {})),
        module=Module(name="m", code="mc", **(module or {})),
    )


class TestOverlayObjects:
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


class TestOverlayTags:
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


class TestOverlayResources:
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


class TestOverlayToMapping:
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
