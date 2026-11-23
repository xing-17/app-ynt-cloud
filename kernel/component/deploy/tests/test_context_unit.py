from __future__ import annotations

import pytest
from omegaconf.errors import ConfigAttributeError, ConfigKeyError, ReadonlyConfigError

from kernel.component.deploy.context import DeployContext
from kernel.workspace import Account, Module, Platform


def _ctx(platform: dict | None = None, account: dict | None = None, module: dict | None = None):
    return DeployContext(
        platform=Platform(name="p", code="pc", **(platform or {})),
        account=Account(name="a", code="ac", account="1", region="cn-shanghai", **(account or {})),
        module=Module(name="m", code="mc", **(module or {})),
    )


class TestContextObjects:
    def test_exposes_objects_by_attribute(self):
        ctx = _ctx()
        assert ctx.platform.code == "pc"
        assert ctx.account.name == "a"
        assert ctx.module.name == "m"


class TestContextTags:
    def test_tags_merge_with_later_layer_winning(self):
        ctx = _ctx(
            platform={"tags": {"a": "p", "b": "p"}},
            account={"tags": {"b": "a", "c": "a"}},
            module={"tags": {"c": "m"}},
        )
        assert ctx.tags == {"a": "p", "b": "a", "c": "m"}

    def test_tags_do_not_mutate_source_objects(self):
        ctx = _ctx(platform={"tags": {"a": "p"}}, module={"tags": {"b": "m"}})
        assert ctx.platform.tags == {"a": "p"}
        assert ctx.module.tags == {"b": "m"}


class TestContextResources:
    def test_supports_item_and_attribute_access(self):
        ctx = _ctx(account={"resources": {"bucket": {"datalake": {"name": "x"}}}})
        assert ctx.resources["bucket"]["datalake"]["name"] == "x"
        assert ctx.resources.bucket.datalake.name == "x"

    def test_nested_mappings_are_merged_deeply(self):
        ctx = _ctx(
            account={"resources": {"bucket": {"a": {"name": "a"}, "b": {"name": "b"}}}},
            module={"resources": {"bucket": {"b": {"name": "B"}, "c": {"name": "c"}}}},
        )
        assert ctx.resources.bucket.a.name == "a"
        assert ctx.resources.bucket.b.name == "B"
        assert ctx.resources.bucket.c.name == "c"

    def test_missing_key_raises(self):
        ctx = _ctx()
        with pytest.raises(ConfigAttributeError):
            ctx.resources.bucket
        with pytest.raises(ConfigKeyError):
            ctx.resources["bucket"]

    def test_resources_are_read_only(self):
        ctx = _ctx(account={"resources": {"bucket": {"name": "x"}}})
        with pytest.raises(ReadonlyConfigError):
            ctx.resources.bucket.name = "y"
