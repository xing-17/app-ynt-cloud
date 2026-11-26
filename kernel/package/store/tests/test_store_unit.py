from __future__ import annotations

import json
import shutil
from datetime import timedelta

import pytest

from kernel.package.item import (
    GithubRepo,
    PackageItemFactory,
    PackageItemKey,
    PackageItemKind,
    PYPICode,
    PYPIWheel,
)
from kernel.package.store import PackageStore

_URL = "https://github.com/octo/demo"

_SPECS = {
    "github": {"kind": "github_repo", "name": "r", "url": _URL, "ref": "v1.2"},
    "code": {"kind": "pypi_code", "name": "c", "package": "demo", "version": "1.0"},
    "wheel": {
        "kind": "pypi_wheel",
        "name": "w",
        "package": "demo",
        "version": "1.0",
        "py_version": "3.11",
        "platform": "manylinux2014_x86_64",
    },
}
_CLASSES = {"github": GithubRepo, "code": PYPICode, "wheel": PYPIWheel}
_RESOLVED = {"sha": "abc123", "version": "9.9"}


@pytest.fixture(autouse=True)
def _fake_fetch(monkeypatch):
    def _fetch(self, dest):
        (dest / "payload.txt").write_text(self.name)
        return dict(_RESOLVED)

    for _cls in _CLASSES.values():
        monkeypatch.setattr(_cls, "fetch", _fetch)


def _store(tmp_path) -> PackageStore:
    return PackageStore(tmp_path / "packages")


def _code(name="c", **kwargs) -> dict:
    return {"kind": "pypi_code", "name": name, "package": "demo", **kwargs}


def _wheel(name="w", **kwargs) -> dict:
    return {**_SPECS["wheel"], "name": name, **kwargs}


@pytest.fixture(params=sorted(_SPECS))
def spec(request) -> dict:
    return dict(_SPECS[request.param])


def _key(spec: dict) -> PackageItemKey:
    return PackageItemKey(kind=spec["kind"], name=spec["name"])


class TestLayout:
    def test_root_is_created(self, tmp_path):
        _s = _store(tmp_path)
        assert _s.path == (tmp_path / "packages").resolve()
        assert _s.path.is_dir()

    def test_item_is_placed_under_kind_and_name(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        _dir = _s.path / "pypi_code" / "c"
        assert sorted(_p.name for _p in _dir.iterdir()) == [".metafile.json", ".package"]
        assert (_dir / ".package" / "payload.txt").read_text() == "c"

    def test_resolve_returns_the_content_directory(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        assert _s.resolve("pypi_code/c") == _s.path / "pypi_code" / "c" / ".package"


class TestAdd:
    def test_returns_the_added_description(self, tmp_path):
        _a = _store(tmp_path).add(_code(version="1.0"))
        assert isinstance(_a, PYPICode)
        assert _a.version == "1.0"

    def test_accepts_instance(self, tmp_path):
        _s = _store(tmp_path)
        _item = PYPICode(name="c", package="demo")
        assert _s.add(_item) == _item
        assert _s.has("pypi_code/c")

    @pytest.mark.parametrize("kind", ["pypi_code", "PYPI_CODE", "Pypi_Code"])
    def test_kind_spelling_does_not_matter(self, tmp_path, kind):
        _s = _store(tmp_path)
        _s.add(_code(kind=kind))
        assert _s.has("pypi_code/c")

    def test_identical_add_is_idempotent(self, tmp_path, monkeypatch):
        _s = _store(tmp_path)
        _s.add(_code())
        monkeypatch.setattr(PYPICode, "fetch", lambda *_a: pytest.fail("fetched twice"))
        assert _s.add(_code()).name == "c"

    def test_conflicting_add_raises(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code(version="1.0"))
        with pytest.raises(ValueError, match="already exists"):
            _s.add(_code(version="2.0"))
        assert _s.get("pypi_code/c").version == "1.0"

    def test_same_name_in_other_kind_does_not_conflict(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code("x"))
        _s.add({"kind": "github_repo", "name": "x", "url": _URL})
        assert len(_s.list()) == 2

    @pytest.mark.parametrize("name", ["../x", "a/b", "", ".hidden", "a\n", None])
    def test_invalid_name(self, tmp_path, name):
        with pytest.raises(ValueError):
            _store(tmp_path).add(_code(name=name))

    @pytest.mark.parametrize("kind", [None, "nope", 3])
    def test_invalid_kind(self, tmp_path, kind):
        with pytest.raises(ValueError):
            _store(tmp_path).add({**_code(), "kind": kind})

    def test_nothing_is_written_for_an_invalid_item(self, tmp_path):
        _s = _store(tmp_path)
        with pytest.raises(ValueError):
            _s.add(_code(name="../x"))
        assert list(_s.path.iterdir()) == []


class TestAddFailure:
    def test_failed_fetch_registers_nothing(self, tmp_path, monkeypatch):
        def _boom(self, dest):
            raise RuntimeError("boom")

        monkeypatch.setattr(PYPICode, "fetch", _boom)
        _s = _store(tmp_path)
        with pytest.raises(RuntimeError, match="boom"):
            _s.add(_code())
        assert not _s.has("pypi_code/c")
        assert _s.list() == []

    def test_failed_fetch_leaves_no_partial_directory(self, tmp_path, monkeypatch):
        def _boom(self, dest):
            (dest / "partial.txt").write_text("x")
            raise RuntimeError("boom")

        monkeypatch.setattr(PYPICode, "fetch", _boom)
        _s = _store(tmp_path)
        with pytest.raises(RuntimeError):
            _s.add(_code())
        assert list((_s.path / "pypi_code").iterdir()) == []

    def test_failure_keeps_an_existing_item_intact(self, tmp_path, monkeypatch):
        _s = _store(tmp_path)
        _s.add(_code())

        def _boom(self, dest):
            raise RuntimeError("boom")

        monkeypatch.setattr(PYPICode, "fetch", _boom)
        _s.remove("pypi_code/c")
        _s.add(_wheel("other"))
        with pytest.raises(RuntimeError):
            _s.add(_code())
        assert _s.has("pypi_wheel/other")

    def test_unwritable_metadata_leaves_nothing(self, tmp_path, monkeypatch):
        from kernel.package.store import PackageMetadata

        def _boom(self, path):
            raise OSError("disk full")

        monkeypatch.setattr(PackageMetadata, "write", _boom)
        _s = _store(tmp_path)
        with pytest.raises(OSError):
            _s.add(_code())
        assert list((_s.path / "pypi_code").iterdir()) == []

    def test_incomplete_directory_is_replaced(self, tmp_path):
        _s = _store(tmp_path)
        _stale = _s.path / "pypi_code" / "c"
        (_stale / ".package").mkdir(parents=True)
        (_stale / ".package" / "stale.txt").write_text("old")
        _s.add(_code())
        assert not (_stale / ".package" / "stale.txt").exists()
        assert (_stale / ".package" / "payload.txt").is_file()


class TestWheel:
    def test_requires_explicit_target(self, tmp_path):
        _data = _wheel()
        del _data["platform"]
        with pytest.raises(ValueError):
            _store(tmp_path).add(_data)

    def test_targets_coexist_under_different_names(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_wheel("demo-py311", py_version="3.11"))
        _s.add(_wheel("demo-py39", py_version="3.9"))
        _loaded = _s.get("pypi_wheel/demo-py39")
        assert isinstance(_loaded, PYPIWheel)
        assert _loaded.py_version == "3.9"
        assert len(_s.list("pypi_wheel")) == 2


class TestKeys:
    def test_key_forms_are_equivalent(self, tmp_path):
        _s = _store(tmp_path)
        _a = _s.add(_code())
        _key = PackageItemKey(kind="pypi_code", name="c")
        assert _s.get(_key) == _s.get("pypi_code/c") == _s.get("pypi_code:c") == _a
        assert _s.get("PYPI_CODE/c") == _a

    @pytest.mark.parametrize(
        "key", [None, 3, "", "c", "pypi_code", "pypi_code/", "nope/c", "pypi_code/../x"]
    )
    def test_malformed_key(self, tmp_path, key):
        for _method in (
            _store(tmp_path).get,
            _store(tmp_path).has,
            _store(tmp_path).remove,
            _store(tmp_path).resolve,
        ):
            with pytest.raises(ValueError):
                _method(key)


class TestRoundTrip:
    def test_get_equals_added(self, tmp_path, spec):
        _s = _store(tmp_path)
        _added = _s.add(spec)
        assert _s.get(_key(spec)) == _added

    def test_description_survives_unchanged(self, tmp_path, spec):
        _s = _store(tmp_path)
        _s.add(spec)
        assert _s.get(_key(spec)).model_dump(mode="json") == spec

    def test_concrete_class_is_restored(self, tmp_path, spec):
        _s = _store(tmp_path)
        _s.add(spec)
        _loaded = _s.get(_key(spec))
        assert type(_loaded) in _CLASSES.values()
        assert _loaded.kind is PackageItemKind.from_string(spec["kind"])

    def test_fresh_store_on_same_root_reads_the_same(self, tmp_path, spec):
        _added = _store(tmp_path).add(spec)
        assert _store(tmp_path).get(_key(spec)) == _added

    def test_instance_in_equals_instance_out(self, tmp_path, spec):
        _s = _store(tmp_path)
        _source = PackageItemFactory.from_mapping(spec)
        _added = _s.add(_source)
        assert _added == _source
        assert _s.get(_key(spec)) == _source

    def test_list_returns_what_get_returns(self, tmp_path, spec):
        _s = _store(tmp_path)
        _s.add(spec)
        assert _s.list() == [_s.get(_key(spec))]

    def test_readding_after_reopen_is_idempotent(self, tmp_path, spec, monkeypatch):
        _first = _store(tmp_path).add(spec)
        for _cls in _CLASSES.values():
            monkeypatch.setattr(_cls, "fetch", lambda *_a: pytest.fail("fetched again"))
        assert _store(tmp_path).add(spec) == _first

    @pytest.mark.parametrize("name", ["a", "pkg.v1-2_x", "A1", "名字"])
    def test_names_survive(self, tmp_path, name):
        _s = _store(tmp_path)
        _s.add(_code(name))
        assert _s.get(f"pypi_code/{name}").name == name


class TestMetadata:
    def test_get_returns_the_description_not_the_resolved_version(self, tmp_path):
        _s = _store(tmp_path)
        _s.add({"kind": "pypi_code", "name": "c", "package": "demo"})
        assert _s.get("pypi_code/c").version is None

    def test_metadata_carries_description_and_resolved(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        _meta = _s.metadata("pypi_code/c")
        assert _meta.package == _s.get("pypi_code/c")
        assert _meta.resolved == _RESOLVED

    def test_fetched_at_is_recent_and_timezone_aware(self, tmp_path):
        from kernel.util.time import ITime

        _s = _store(tmp_path)
        _s.add(_code())
        _at = _s.metadata("pypi_code/c").fetched_at
        assert _at.tzinfo is not None
        assert abs(ITime.current_datetime("UTC") - _at) < timedelta(minutes=1)

    def test_metafile_is_the_serialized_metadata(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        _raw = json.loads((_s.path / "pypi_code" / "c" / ".metafile.json").read_text())
        assert set(_raw) == {"package", "resolved", "fetched_at"}
        assert _raw["resolved"] == _RESOLVED

    def test_resolved_survives_a_reopen(self, tmp_path):
        _store(tmp_path).add(_code())
        assert _store(tmp_path).metadata("pypi_code/c").resolved == _RESOLVED

    def test_readd_does_not_change_resolved(self, tmp_path, monkeypatch):
        _s = _store(tmp_path)
        _s.add(_code())
        _first = _s.metadata("pypi_code/c")
        monkeypatch.setattr(PYPICode, "fetch", lambda *_a: {"sha": "other"})
        _s.add(_code())
        assert _s.metadata("pypi_code/c") == _first


class TestDamagedStore:
    def _added(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        return _s, _s.path / "pypi_code" / "c" / ".metafile.json"

    def test_missing_is_key_error(self, tmp_path):
        with pytest.raises(KeyError):
            _store(tmp_path).get("pypi_code/nope")

    def test_incomplete_directory_is_key_error(self, tmp_path):
        _s = _store(tmp_path)
        (_s.path / "pypi_code" / "c").mkdir(parents=True)
        with pytest.raises(KeyError):
            _s.get("pypi_code/c")

    @pytest.mark.parametrize("text", ["", "{", "not json", "[]", "null", "{}", '{"package": null}'])
    def test_unreadable_metafile_is_value_error_not_key_error(self, tmp_path, text):
        _s, _file = self._added(tmp_path)
        _file.write_text(text)
        with pytest.raises(ValueError, match="Unreadable metafile"):
            _s.get("pypi_code/c")

    def test_non_utf8_metafile_is_value_error(self, tmp_path):
        _s, _file = self._added(tmp_path)
        _file.write_bytes(b"\xff\xfe\x00")
        with pytest.raises(ValueError, match="Unreadable metafile"):
            _s.get("pypi_code/c")

    def test_unknown_field_in_metafile_is_rejected(self, tmp_path):
        _s, _file = self._added(tmp_path)
        _meta = json.loads(_file.read_text())
        _meta["package"]["surprise"] = 1
        _file.write_text(json.dumps(_meta))
        with pytest.raises(ValueError):
            _s.get("pypi_code/c")

    def test_copied_directory_does_not_answer_for_another_name(self, tmp_path):
        _s, _file = self._added(tmp_path)
        shutil.copytree(_file.parent, _s.path / "pypi_code" / "d")
        with pytest.raises(ValueError, match="describes pypi_code/c"):
            _s.get("pypi_code/d")

    def test_directory_under_the_wrong_kind_is_rejected(self, tmp_path):
        _s, _file = self._added(tmp_path)
        shutil.copytree(_file.parent, _s.path / "github_repo" / "c")
        with pytest.raises(ValueError):
            _s.get("github_repo/c")

    def test_wrong_directory_is_not_adopted_by_add(self, tmp_path):
        _s, _file = self._added(tmp_path)
        shutil.copytree(_file.parent, _s.path / "pypi_code" / "d")
        with pytest.raises(ValueError):
            _s.add(_code("d"))

    def test_resolve_does_not_hide_a_damaged_metafile(self, tmp_path):
        _s, _file = self._added(tmp_path)
        _file.write_text("{")
        with pytest.raises(ValueError):
            _s.resolve("pypi_code/c")


class TestList:
    def test_empty(self, tmp_path):
        assert _store(tmp_path).list() == []

    def test_all_and_by_kind_sorted(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code("b"))
        _s.add(_code("a"))
        _s.add({"kind": "github_repo", "name": "r", "url": _URL})
        assert [str(_x.key) for _x in _s.list()] == [
            "github_repo/r",
            "pypi_code/a",
            "pypi_code/b",
        ]
        assert [_x.name for _x in _s.list("pypi_code")] == ["a", "b"]
        assert [_x.name for _x in _s.list(PackageItemKind.PYPI_CODE)] == ["a", "b"]

    def test_invalid_kind(self, tmp_path):
        with pytest.raises(ValueError):
            _store(tmp_path).list("nope")

    def test_skips_incomplete_hidden_and_oddly_named_entries(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code("ok"))
        _kind_dir = _s.path / "pypi_code"
        (_kind_dir / "partial").mkdir()
        (_kind_dir / ".tmp-abc").mkdir()
        (_kind_dir / "not a name").mkdir()
        (_kind_dir / "stray.txt").write_text("x")
        assert [_x.name for _x in _s.list()] == ["ok"]


class TestResolveAndRemove:
    def test_resolve_needs_no_fetch(self, tmp_path, monkeypatch):
        _s = _store(tmp_path)
        _s.add(_code())
        monkeypatch.setattr(PYPICode, "fetch", lambda *_a: pytest.fail("fetched"))
        assert (_s.resolve("pypi_code/c") / "payload.txt").read_text() == "c"

    def test_resolve_missing_raises_key_error(self, tmp_path):
        with pytest.raises(KeyError):
            _store(tmp_path).resolve("pypi_code/c")

    def test_remove(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code())
        _s.remove("pypi_code/c")
        assert not _s.has("pypi_code/c")
        assert not (_s.path / "pypi_code" / "c").exists()

    def test_remove_only_touches_the_given_item(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code("a"))
        _s.add(_code("b"))
        _s.remove("pypi_code/a")
        assert [_x.name for _x in _s.list()] == ["b"]

    def test_remove_missing_raises(self, tmp_path):
        with pytest.raises(KeyError):
            _store(tmp_path).remove("pypi_code/c")

    def test_readd_after_remove_with_new_description(self, tmp_path):
        _s = _store(tmp_path)
        _s.add(_code(version="1.0"))
        _s.remove("pypi_code/c")
        assert _s.add(_code(version="2.0")).version == "2.0"
