from __future__ import annotations

from kernel.domain import Platform


class TestPlatformFields:
    def test_kind_is_platform(self):
        assert Platform.kind == "platform"

    def test_account_and_region_default_to_none(self):
        obj = Platform(name="n", code="c")
        assert obj.account is None
        assert obj.region is None

    def test_account_and_region_can_be_set(self):
        obj = Platform(name="n", code="c", account="1234", region="r")
        assert (obj.account, obj.region) == ("1234", "r")


class TestPlatformHeadline:
    def test_headline_is_name(self):
        assert Platform(name="n", code="c").headline == "n"

    def test_headline_falls_back_to_code_without_name(self):
        assert Platform(code="c", alias="a").headline == "c (a)"

    def test_headline_appends_alias_when_set(self):
        assert Platform(name="n", code="c", alias="a").headline == "n (a)"

    def test_headline_follows_assignment(self):
        obj = Platform(name="n", code="c")
        obj.alias = "a"
        assert obj.headline == "n (a)"


class TestPlatformFromYaml:
    def test_from_yaml_builds_platform(self, tmp_path):
        path = tmp_path / "platform.yml"
        path.write_text("platform:\n  name: n\n  code: c\n  region: r\n")
        obj = Platform.from_yaml(path)
        assert obj.region == "r"
        assert obj.account is None
