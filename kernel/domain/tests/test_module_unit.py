from __future__ import annotations

from kernel.domain import Module


class TestModule:
    def test_kind_is_module(self):
        assert Module.kind == "module"

    def test_headline_is_name_even_with_alias(self):
        assert Module(name="n", code="c", alias="a").headline == "n"

    def test_from_yaml_builds_module(self, tmp_path):
        path = tmp_path / "module.yml"
        path.write_text("module:\n  name: n\n  code: c\n  tags:\n    team: x\n")
        obj = Module.from_yaml(path)
        assert obj.name == "n"
        assert obj.tags == {"team": "x"}


class TestModuleDependsOn:
    def test_defaults_to_empty_and_is_not_shared(self):
        assert Module(name="a", code="a").depends_on == []
        assert Module(name="a", code="a").depends_on is not Module(name="b", code="b").depends_on

    def test_loaded_from_yaml(self, tmp_path):
        _file = tmp_path / "module.yml"
        _file.write_text("module:\n  name: n\n  code: n\n  depends_on: [storage]\n")
        assert Module.from_yaml(_file).depends_on == ["storage"]
