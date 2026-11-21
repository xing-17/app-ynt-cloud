from __future__ import annotations

from kernel.workspace import Module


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
