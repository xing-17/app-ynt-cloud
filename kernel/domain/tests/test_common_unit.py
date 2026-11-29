from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from kernel.domain import DefinitionError, DomainObjectError, IDomainObject


class _Sample(IDomainObject):
    kind = "sample"


def _write(tmp_path: Path, text: str) -> Path:
    _path = tmp_path / "sample.yml"
    _path.write_text(text)
    return _path


class TestIDomainObjectFields:
    def test_required_fields_only_uses_defaults(self):
        obj = _Sample(code="c")
        assert obj.name is None
        assert obj.alias == ""
        assert obj.description == ""
        assert obj.tags == {}

    def test_missing_code_raises(self):
        with pytest.raises(ValidationError):
            _Sample(name="n")

    def test_empty_code_raises(self):
        with pytest.raises(ValidationError):
            _Sample(name="n", code="")

    def test_tags_default_is_not_shared_between_instances(self):
        first = _Sample(name="a", code="a")
        second = _Sample(name="b", code="b")
        assert first.tags is not second.tags

    def test_tags_values_must_be_strings(self):
        with pytest.raises(ValidationError):
            _Sample(name="n", code="c", tags={"k": 1})


class TestIDomainObjectModelConfig:
    def test_extra_fields_are_rejected(self):
        with pytest.raises(ValidationError):
            _Sample(name="n", code="c", foo="bar")

    def test_from_yaml_rejects_unknown_key(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n  resouces: {}\n")
        with pytest.raises(DefinitionError):
            _Sample.from_yaml(path)

    def test_instance_is_mutable(self):
        obj = _Sample(name="n", code="c")
        obj.code = "z"
        assert obj.code == "z"


class TestIDomainObjectHeadline:
    def test_headline_defaults_to_name(self):
        assert _Sample(name="n", code="c").headline == "n"

    def test_headline_falls_back_to_code_without_name(self):
        assert _Sample(code="c").headline == "c"

    def test_headline_follows_field_assignment(self):
        obj = _Sample(name="n", code="c")
        obj.name = "m"
        assert obj.headline == "m"

    def test_headline_follows_model_copy_update(self):
        obj = _Sample(name="n", code="c")
        assert obj.model_copy(update={"name": "m"}).headline == "m"

    def test_headline_is_included_in_model_dump(self):
        assert _Sample(name="n", code="c").model_dump()["headline"] == "n"


class TestIDomainObjectToMapping:
    def test_to_mapping_excludes_headline(self):
        mapping = _Sample(name="n", code="c").to_mapping()
        assert "headline" not in mapping

    def test_to_mapping_keeps_fields(self):
        mapping = _Sample(name="n", code="c").to_mapping()
        assert mapping["name"] == "n"
        assert mapping["code"] == "c"


class TestIDomainObjectFromYaml:
    def test_from_yaml_builds_instance_from_kind_section(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n  alias: a\n")
        obj = _Sample.from_yaml(path)
        assert isinstance(obj, _Sample)
        assert (obj.name, obj.code, obj.alias) == ("n", "c", "a")

    def test_from_yaml_accepts_str_path(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        assert _Sample.from_yaml(str(path)).name == "n"

    def test_from_yaml_missing_file_raises_definition_error(self, tmp_path):
        with pytest.raises(DefinitionError, match="YAML not found"):
            _Sample.from_yaml(tmp_path / "nope.yml")

    def test_from_yaml_malformed_yaml_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "sample: [unclosed")
        with pytest.raises(DefinitionError, match="Failed to read YAML"):
            _Sample.from_yaml(path)

    def test_from_yaml_top_level_not_dict_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "- a\n- b\n")
        with pytest.raises(DefinitionError, match="dictionary at top level"):
            _Sample.from_yaml(path)

    def test_from_yaml_empty_file_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "")
        with pytest.raises(DefinitionError):
            _Sample.from_yaml(path)

    def test_from_yaml_missing_kind_key_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "other:\n  name: n\n  code: c\n")
        with pytest.raises(DefinitionError, match="must has key 'sample'"):
            _Sample.from_yaml(path)

    def test_from_yaml_kind_section_not_dict_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "sample: text\n")
        with pytest.raises(DefinitionError, match="must has key 'sample'"):
            _Sample.from_yaml(path)

    def test_from_yaml_invalid_content_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n")
        with pytest.raises(DefinitionError, match="validation error"):
            _Sample.from_yaml(path)

    def test_from_yaml_directory_path_raises_domain_object_error(self, tmp_path):
        with pytest.raises(DomainObjectError) as exc:
            _Sample.from_yaml(tmp_path)
        assert not isinstance(exc.value, DefinitionError)


class TestIDomainObjectDotenv:
    def test_without_source_has_no_path_and_empty_dotenv(self):
        obj = _Sample(name="n", code="c")
        assert obj.dotenv_path is None
        assert obj.dotenv == {}

    def test_from_yaml_loads_sibling_env_file(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        (tmp_path / "sample.env").write_text("TOKEN=abc\n")
        obj = _Sample.from_yaml(path)
        assert obj.dotenv_path == path.with_suffix(".env")
        assert obj.dotenv == {"TOKEN": "abc"}

    def test_from_yaml_missing_env_file_gives_empty_dotenv(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        assert _Sample.from_yaml(path).dotenv == {}

    def test_from_yaml_env_path_is_a_directory_raises_definition_error(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        (tmp_path / "sample.env").mkdir()
        with pytest.raises(DefinitionError, match="Failed to read dotenv file"):
            _Sample.from_yaml(path)

    def test_env_files_are_per_object_in_a_shared_directory(self, tmp_path):
        a = tmp_path / "a.yml"
        b = tmp_path / "b.yml"
        a.write_text("sample:\n  name: a\n  code: a\n")
        b.write_text("sample:\n  name: b\n  code: b\n")
        (tmp_path / "a.env").write_text("K=1\n")
        assert _Sample.from_yaml(a).dotenv == {"K": "1"}
        assert _Sample.from_yaml(b).dotenv == {}

    def test_dotenv_is_a_copy_and_excluded_from_to_mapping(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        (tmp_path / "sample.env").write_text("TOKEN=abc\n")
        obj = _Sample.from_yaml(path)
        obj.dotenv["TOKEN"] = "changed"
        assert obj.dotenv == {"TOKEN": "abc"}
        assert "TOKEN" not in str(obj.to_mapping())


class TestIDomainObjectSource:
    def test_source_is_resolved_path_of_yaml(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        obj = _Sample.from_yaml(str(path))
        assert isinstance(obj.source, Path)
        assert obj.source == path.resolve()

    def test_source_resolves_relative_path(self, tmp_path, monkeypatch):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        monkeypatch.chdir(tmp_path)
        assert _Sample.from_yaml(path.name).source == path.resolve()

    def test_source_is_not_dumped_in_mapping(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        obj = _Sample.from_yaml(path)
        assert "source" not in obj.to_mapping()
        assert "_source" not in obj.to_mapping()

    def test_source_unset_for_directly_constructed_instance(self):
        _s = _Sample(name="n", code="c").source
        assert _s is None


class TestIDomainObjectFromYamlTemplating:
    def test_renders_reference_to_sibling_field(self, tmp_path):
        path = _write(
            tmp_path,
            'sample:\n  name: n\n  code: c\n  alias: "{{ sample.name }}-x"\n',
        )
        assert _Sample.from_yaml(path).alias == "n-x"

    def test_renders_reference_inside_nested_mapping(self, tmp_path):
        path = _write(
            tmp_path,
            "sample:\n"
            "  name: n\n"
            "  code: c\n"
            "  resources:\n"
            '    ref: "{{ sample.name }}-{{ sample.code }}"\n',
        )
        assert _Sample.from_yaml(path).resources == {"ref": "n-c"}

    def test_plain_yaml_without_placeholders_is_unchanged(self, tmp_path):
        path = _write(tmp_path, "sample:\n  name: n\n  code: c\n")
        assert _Sample.from_yaml(path).to_mapping()["name"] == "n"

    def test_unquoted_placeholder_raises_definition_error(self, tmp_path):
        path = _write(
            tmp_path,
            "sample:\n  name: n\n  code: c\n  alias: {{ sample.name }}\n",
        )
        with pytest.raises(DefinitionError, match="Failed to read YAML"):
            _Sample.from_yaml(path)

    def test_reference_to_undefined_root_raises_definition_error(self, tmp_path):
        path = _write(
            tmp_path,
            'sample:\n  name: n\n  code: c\n  alias: "{{ missing.name }}"\n',
        )
        with pytest.raises(DefinitionError, match="Template rendering error"):
            _Sample.from_yaml(path)

    def test_bare_undefined_name_raises_instead_of_rendering_empty(self, tmp_path):
        path = _write(
            tmp_path,
            'sample:\n  name: n\n  code: c\n  alias: "{{ missing }}"\n',
        )
        with pytest.raises(DefinitionError, match="'missing' is undefined"):
            _Sample.from_yaml(path)

    def test_reference_to_undefined_field_of_kind_raises_definition_error(self, tmp_path):
        path = _write(
            tmp_path,
            'sample:\n  name: n\n  code: c\n  alias: "{{ sample.nope }}"\n',
        )
        with pytest.raises(DefinitionError, match="Template rendering error"):
            _Sample.from_yaml(path)

    def test_template_syntax_error_raises_definition_error(self, tmp_path):
        path = _write(
            tmp_path,
            'sample:\n  name: n\n  code: c\n  alias: "{% if %}"\n',
        )
        with pytest.raises(DefinitionError, match="Template rendering error"):
            _Sample.from_yaml(path)
