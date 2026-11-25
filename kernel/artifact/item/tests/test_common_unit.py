from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

import pytest
from pydantic import TypeAdapter, ValidationError

from kernel.artifact import item as item_pkg
from kernel.artifact.item import (
    ArtifactKind,
    BaseArtifact,
    GithubRepo,
    PYPICode,
    PYPIWheel,
)

from ._helpers import siblings


class _Dummy(BaseArtifact):
    kind: Literal[ArtifactKind.PYPI_CODE] = ArtifactKind.PYPI_CODE

    def _fetch(self, path: Path) -> dict:
        (path / "hello.txt").write_text("hi")
        return {"sha": "abc"}


class _Boom(BaseArtifact):
    kind: Literal[ArtifactKind.PYPI_CODE] = ArtifactKind.PYPI_CODE

    def _fetch(self, path: Path) -> dict:
        (path / "partial.txt").write_text("x")
        raise RuntimeError("boom")


class _NoFetch(BaseArtifact):
    kind: Literal[ArtifactKind.PYPI_CODE] = ArtifactKind.PYPI_CODE


def test_package_exports():
    assert set(item_pkg.__all__) == {
        "ArtifactKind",
        "BaseArtifact",
        "GithubRepo",
        "PYPICode",
        "PYPIWheel",
    }


def test_kinds_are_discriminable_in_union(tmp_path):
    _adapter = TypeAdapter(GithubRepo | PYPICode | PYPIWheel)
    _a = _adapter.validate_python(
        {"name": "a", "path": tmp_path / "a", "kind": "PYPI_CODE", "package": "six"}
    )
    _b = _adapter.validate_python(
        {
            "name": "b",
            "path": tmp_path / "b",
            "kind": "PYPI_WHEEL",
            "package": "six",
            "py_version": "3.11",
            "platform": "any",
        }
    )
    _c = _adapter.validate_python(
        {
            "name": "c",
            "path": tmp_path / "c",
            "kind": "GITHUB_REPO",
            "url": "https://github.com/o/r",
        }
    )
    assert (type(_a), type(_b), type(_c)) == (PYPICode, PYPIWheel, GithubRepo)


class TestArtifactKind:
    def test_values(self):
        assert ArtifactKind.GITHUB_REPO == "GITHUB_REPO"
        assert ArtifactKind.PYPI_WHEEL == "PYPI_WHEEL"
        assert ArtifactKind.PYPI_CODE == "PYPI_CODE"

    @pytest.mark.parametrize("raw", ["github_repo", "GITHUB_REPO", "Github_Repo"])
    def test_from_str_is_case_insensitive(self, raw):
        assert ArtifactKind.from_str(raw) is ArtifactKind.GITHUB_REPO

    def test_from_str_unknown(self):
        with pytest.raises(ValueError, match="Unknown artifact kind: nope"):
            ArtifactKind.from_str("nope")

    def test_from_str_hides_inner_exception(self):
        with pytest.raises(ValueError) as _info:
            ArtifactKind.from_str("nope")
        assert _info.value.__suppress_context__ is True


class TestValidation:
    @pytest.mark.parametrize(
        "name", ["a", "a1", "my-pkg", "my_pkg", "pkg.v1", "1abc", "_x", "a-b.c_d"]
    )
    def test_valid_name(self, tmp_path, name):
        assert _Dummy(name=name, path=tmp_path / "x").name == name

    @pytest.mark.parametrize(
        "name",
        ["", "-a", ".a", "a/b", "../a", "a b", "a\n", "a/", "a\\b", "名字/x"],
    )
    def test_invalid_name(self, tmp_path, name):
        with pytest.raises(ValidationError, match="Invalid name"):
            _Dummy(name=name, path=tmp_path / "x")

    def test_path_is_resolved(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "sub" / ".." / "x")
        assert _a.path == (tmp_path / "x").resolve()

    def test_path_expands_user(self):
        _a = _Dummy(name="a", path="~/some-artifact-dir")
        assert _a.path == Path("~/some-artifact-dir").expanduser().resolve()

    def test_path_accepts_str(self, tmp_path):
        assert _Dummy(name="a", path=str(tmp_path / "x")).path == (tmp_path / "x").resolve()

    def test_extra_forbidden(self, tmp_path):
        with pytest.raises(ValidationError):
            _Dummy(name="a", path=tmp_path, bogus=1)

    def test_frozen(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "x")
        with pytest.raises(ValidationError):
            _a.name = "b"

    def test_name_and_path_required(self, tmp_path):
        with pytest.raises(ValidationError):
            _Dummy(path=tmp_path)
        with pytest.raises(ValidationError):
            _Dummy(name="a")

    def test_kind_required_on_base(self, tmp_path):
        with pytest.raises(ValidationError):
            BaseArtifact(name="a", path=tmp_path)

    def test_hashable_equal(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "x")
        _b = _Dummy(name="a", path=tmp_path / "x")
        assert _a == _b
        assert hash(_a) == hash(_b)


class TestPaths:
    def test_class_constants(self):
        assert BaseArtifact.metafile == ".artifact.json"
        assert BaseArtifact.content == ".artifact"

    def test_derived_paths(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "x")
        assert _a.metafile_path == _a.path / ".artifact.json"
        assert _a.content_path == _a.path / ".artifact"


class TestToMapping:
    def test_excludes_path_and_is_json_compatible(self, tmp_path):
        _m = _Dummy(name="a", path=tmp_path / "x").to_mapping()
        assert _m == {"name": "a", "kind": "PYPI_CODE"}
        json.dumps(_m)

    def test_github(self, tmp_path):
        _m = GithubRepo(
            name="g", path=tmp_path, url="https://github.com/o/r", ref="v1"
        ).to_mapping()
        assert _m == {
            "name": "g",
            "kind": "GITHUB_REPO",
            "url": "https://github.com/o/r",
            "ref": "v1",
        }

    def test_pypi_code(self, tmp_path):
        _m = PYPICode(name="c", path=tmp_path, package="six").to_mapping()
        assert _m == {"name": "c", "kind": "PYPI_CODE", "package": "six", "version": None}

    def test_pypi_wheel(self, tmp_path):
        _m = PYPIWheel(
            name="w", path=tmp_path, package="six", version="1.0", py_version="3.11", platform="any"
        ).to_mapping()
        assert _m == {
            "name": "w",
            "kind": "PYPI_WHEEL",
            "package": "six",
            "version": "1.0",
            "py_version": "3.11",
            "platform": "any",
        }


class TestPutMetafile:
    def test_writes_expected_structure(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "x")
        _a.put_metafile(tmp_path, {"sha": "abc", "名": "值"})
        _text = (tmp_path / ".artifact.json").read_text(encoding="utf-8")
        _meta = json.loads(_text)
        assert set(_meta) == {"artifact", "resolved", "fetched_at"}
        assert _meta["artifact"] == _a.to_mapping()
        assert _meta["resolved"] == {"sha": "abc", "名": "值"}
        assert "名" in _text

    def test_fetched_at_is_utc_iso(self, tmp_path):
        _Dummy(name="a", path=tmp_path / "x").put_metafile(tmp_path, {})
        _meta = json.loads((tmp_path / ".artifact.json").read_text())
        _dt = datetime.fromisoformat(_meta["fetched_at"])
        assert _dt.utcoffset().total_seconds() == 0

    def test_overwrites_existing(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "x")
        _a.put_metafile(tmp_path, {"n": 1})
        _a.put_metafile(tmp_path, {"n": 2})
        assert json.loads((tmp_path / ".artifact.json").read_text())["resolved"] == {"n": 2}


class TestResolve:
    def test_fetches_into_path(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "root" / "kind" / "a")
        _content = _a.resolve()
        assert _content == _a.content_path
        assert (_content / "hello.txt").read_text() == "hi"
        _meta = json.loads(_a.metafile_path.read_text())
        assert _meta["resolved"] == {"sha": "abc"}
        assert _meta["artifact"]["name"] == "a"

    def test_creates_missing_parents(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "deep" / "er" / "a")
        assert _a.resolve().is_dir()

    def test_no_tmp_leftover_on_success(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "root" / "a")
        _a.resolve()
        assert siblings(_a.path) == ["a"]

    def test_second_call_does_not_refetch(self, tmp_path, monkeypatch):
        _a = _Dummy(name="a", path=tmp_path / "root" / "a")
        _a.resolve()
        _calls: list[int] = []
        monkeypatch.setattr(_Dummy, "_fetch", lambda self, p: _calls.append(1) or {})
        assert _a.resolve() == _a.content_path
        assert _calls == []

    def test_metafile_marks_completeness(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "root" / "a")
        _a.resolve()
        _a.metafile_path.unlink()
        (_a.content_path / "stale.txt").write_text("old")
        _a.resolve()
        assert not (_a.content_path / "stale.txt").exists()
        assert _a.metafile_path.is_file()

    def test_replaces_incomplete_existing_dir(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "root" / "a")
        _a.path.mkdir(parents=True)
        (_a.path / "junk").write_text("junk")
        _a.resolve()
        assert not (_a.path / "junk").exists()
        assert (_a.content_path / "hello.txt").is_file()

    def test_failed_fetch_leaves_nothing(self, tmp_path):
        _a = _Boom(name="a", path=tmp_path / "root" / "a")
        with pytest.raises(RuntimeError, match="boom"):
            _a.resolve()
        assert not _a.path.exists()
        assert siblings(_a.path) == []

    def test_failed_fetch_keeps_previous_incomplete_dir(self, tmp_path):
        _a = _Boom(name="a", path=tmp_path / "root" / "a")
        _a.path.mkdir(parents=True)
        (_a.path / "junk").write_text("junk")
        with pytest.raises(RuntimeError):
            _a.resolve()
        assert (_a.path / "junk").read_text() == "junk"
        assert siblings(_a.path) == ["a"]

    def test_base_fetch_not_implemented(self, tmp_path):
        _a = _NoFetch(name="a", path=tmp_path / "root" / "a")
        with pytest.raises(NotImplementedError):
            _a.resolve()
        assert siblings(_a.path) == []

    def test_distinct_artifacts_are_independent(self, tmp_path):
        _a = _Dummy(name="a", path=tmp_path / "root" / "a")
        _b = _Dummy(name="b", path=tmp_path / "root" / "b")
        _a.resolve()
        _b.resolve()
        assert siblings(_a.path) == ["a", "b"]


class TestFromMapping:
    def test_inverse_of_to_mapping(self, tmp_path):
        _a = GithubRepo(name="r", path=tmp_path / "r", url="https://github.com/octo/demo", ref="v1")
        _b = GithubRepo.from_mapping(_a.to_mapping(), tmp_path / "r")
        assert _b == _a

    def test_kind_may_be_omitted_on_concrete_class(self, tmp_path):
        _a = PYPICode.from_mapping({"name": "c", "package": "demo"}, tmp_path / "c")
        assert _a.kind is ArtifactKind.PYPI_CODE
        assert _a.path == (tmp_path / "c").resolve()

    def test_returns_the_called_class(self, tmp_path):
        _a = PYPIWheel.from_mapping(
            {"name": "w", "package": "demo", "py_version": "3.11", "platform": "win_amd64"},
            tmp_path,
        )
        assert type(_a) is PYPIWheel

    def test_kind_of_other_class_rejected(self, tmp_path):
        with pytest.raises(ValidationError):
            GithubRepo.from_mapping({"kind": "PYPI_CODE", "name": "c", "package": "demo"}, tmp_path)

    def test_path_in_data_is_overridden(self, tmp_path):
        _a = PYPICode.from_mapping(
            {"name": "c", "package": "demo", "path": "/elsewhere"}, tmp_path / "c"
        )
        assert _a.path == (tmp_path / "c").resolve()
