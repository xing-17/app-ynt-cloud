from __future__ import annotations

from kernel.bootstrap.tests._helpers import make_context


class TestBootstrapContext:
    def test_state_bucket_is_generated_from_codes(self):
        assert make_context().state_bucket == "ynt-prod-pulumi-state"

    def test_state_bucket_can_be_overridden_by_account_bootstrap(self):
        _ctx = make_context(account={"bootstrap": {"state_bucket": "custom"}})
        assert _ctx.state_bucket == "custom"

    def test_account_id_and_region_prefer_platform(self):
        _ctx = make_context(platform={"account": "9", "region": "cn-beijing"})
        assert (_ctx.account_id, _ctx.region) == ("9", "cn-beijing")

    def test_account_id_and_region_fall_back_to_account(self):
        _ctx = make_context()
        assert (_ctx.account_id, _ctx.region) == ("1234", "cn-shanghai")

    def test_tags_account_overrides_platform(self):
        _ctx = make_context(
            platform={"tags": {"a": "p", "b": "p"}},
            account={"tags": {"b": "a"}},
        )
        assert _ctx.tags == {"a": "p", "b": "a"}

    def test_bootstrap_is_a_copy(self):
        _ctx = make_context(account={"bootstrap": {"k": "v"}})
        _ctx.bootstrap["k"] = "changed"
        assert _ctx.account.bootstrap["k"] == "v"

    def test_dotenv_returns_a_fresh_copy(self):
        _ctx = make_context(dotenv={"K": "v"})
        _ctx.dotenv["K"] = "x"
        assert _ctx.dotenv == {"K": "v"}

    def test_to_mapping_excludes_dotenv(self):
        _mapping = make_context(dotenv={"K": "v"}).to_mapping()
        assert "dotenv" not in _mapping
        assert _mapping["state_bucket"] == "ynt-prod-pulumi-state"
