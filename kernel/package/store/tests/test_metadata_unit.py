from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from kernel.package.item import GithubRepo, PYPICode, PYPIWheel
from kernel.package.store import PackageMetadata

_NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def _meta(**kwargs) -> PackageMetadata:
    kwargs.setdefault("package", {"kind": "pypi_code", "name": "c", "package": "demo"})
    kwargs.setdefault("resolved", {"version": "1.0"})
    kwargs.setdefault("fetched_at", _NOW)
    return PackageMetadata(**kwargs)


class TestModel:
    @pytest.mark.parametrize(
        ("package", "cls"),
        [
            ({"kind": "github_repo", "name": "r", "url": "https://github.com/o/r"}, GithubRepo),
            ({"kind": "pypi_code", "name": "c", "package": "demo"}, PYPICode),
            (
                {
                    "kind": "pypi_wheel",
                    "name": "w",
                    "package": "demo",
                    "py_version": "3.11",
                    "platform": "any",
                },
                PYPIWheel,
            ),
        ],
    )
    def test_package_is_parsed_to_the_concrete_class(self, package, cls):
        assert type(_meta(package=package).package) is cls

    def test_resolved_defaults_to_empty(self):
        assert (
            PackageMetadata(
                package={"kind": "pypi_code", "name": "c", "package": "demo"},
                fetched_at=_NOW,
            ).resolved
            == {}
        )

    def test_unknown_field_rejected(self):
        with pytest.raises(ValueError):
            _meta(surprise=1)

    def test_is_frozen(self):
        with pytest.raises(ValueError):
            _meta().resolved = {}


class TestFile:
    def test_roundtrip(self, tmp_path):
        _m = _meta(resolved={"sha": "abc", "名": "值"})
        _m.write(tmp_path / "m.json")
        assert PackageMetadata.read(tmp_path / "m.json") == _m

    def test_file_is_readable_json(self, tmp_path):
        _meta().write(tmp_path / "m.json")
        _data = json.loads((tmp_path / "m.json").read_text(encoding="utf-8"))
        assert _data["package"] == {
            "name": "c",
            "kind": "pypi_code",
            "package": "demo",
            "version": None,
        }
        assert _data["resolved"] == {"version": "1.0"}
        assert _data["fetched_at"].startswith("2026-01-02T03:04:05")

    def test_non_ascii_is_kept_as_is(self, tmp_path):
        _meta(resolved={"名": "值"}).write(tmp_path / "m.json")
        assert "名" in (tmp_path / "m.json").read_text(encoding="utf-8")

    def test_fetched_at_keeps_its_timezone(self, tmp_path):
        _meta().write(tmp_path / "m.json")
        assert PackageMetadata.read(tmp_path / "m.json").fetched_at == _NOW

    def test_write_overwrites(self, tmp_path):
        _meta(resolved={"n": 1}).write(tmp_path / "m.json")
        _meta(resolved={"n": 2}).write(tmp_path / "m.json")
        assert PackageMetadata.read(tmp_path / "m.json").resolved == {"n": 2}


class TestReadDamaged:
    @pytest.mark.parametrize(
        "text",
        [
            "",
            "{",
            "not json",
            "[]",
            "null",
            "{}",
            '{"package": null, "fetched_at": "2026-01-01T00:00:00Z"}',
            '{"package": {"kind": "nope", "name": "c"}, "fetched_at": "2026-01-01T00:00:00Z"}',
            '{"package": {"kind": "pypi_code", "name": "c", "package": "d"}}',
            '{"package": {"kind": "pypi_code", "name": "c", "package": "d"}, "fetched_at": "x"}',
        ],
    )
    def test_is_value_error_with_path(self, tmp_path, text):
        _file = tmp_path / "m.json"
        _file.write_text(text)
        with pytest.raises(ValueError, match="Unreadable metafile") as _info:
            PackageMetadata.read(_file)
        assert str(_file) in str(_info.value)

    def test_non_utf8(self, tmp_path):
        _file = tmp_path / "m.json"
        _file.write_bytes(b"\xff\xfe\x00")
        with pytest.raises(ValueError, match="Unreadable metafile"):
            PackageMetadata.read(_file)

    def test_unknown_field_in_package(self, tmp_path):
        _file = tmp_path / "m.json"
        _meta().write(_file)
        _data = json.loads(_file.read_text())
        _data["package"]["surprise"] = 1
        _file.write_text(json.dumps(_data))
        with pytest.raises(ValueError, match="Unreadable metafile"):
            PackageMetadata.read(_file)

    def test_missing_file_is_not_hidden_as_value_error(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            PackageMetadata.read(tmp_path / "absent.json")
