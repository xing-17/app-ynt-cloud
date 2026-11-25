from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kernel.artifact.item import ArtifactKind, PYPIWheel
from kernel.util.pip import IPip

from ._helpers import fake_download, siblings


def _wheel(tmp_path, **kwargs) -> PYPIWheel:
    kwargs.setdefault("package", "demo")
    kwargs.setdefault("py_version", "3.11")
    kwargs.setdefault("platform", "manylinux2014_x86_64")
    return PYPIWheel(name="w", path=tmp_path / "root" / "w", **kwargs)


class TestValidation:
    def test_defaults(self, tmp_path):
        _w = _wheel(tmp_path)
        assert _w.kind is ArtifactKind.PYPI_WHEEL
        assert _w.version is None

    @pytest.mark.parametrize("py_version", ["3.11", "3.9", "2.7", "3.100"])
    def test_valid_py_version(self, tmp_path, py_version):
        assert _wheel(tmp_path, py_version=py_version).py_version == py_version

    @pytest.mark.parametrize(
        "py_version", ["", "3", "3.11.2", "py311", "3.x", "-3.11", "3.11\n", "3. 11"]
    )
    def test_invalid_py_version(self, tmp_path, py_version):
        with pytest.raises(ValidationError):
            _wheel(tmp_path, py_version=py_version)

    @pytest.mark.parametrize(
        "platform",
        ["any", "manylinux2014_x86_64", "macosx_11_0_arm64", "win_amd64", "linux.x86_64", "A1"],
    )
    def test_valid_platform(self, tmp_path, platform):
        assert _wheel(tmp_path, platform=platform).platform == platform

    @pytest.mark.parametrize(
        "platform", ["", "-x", "--index-url=e", "_x", ".x", "a b", "a;b", "a-b", "a\n"]
    )
    def test_invalid_platform(self, tmp_path, platform):
        with pytest.raises(ValidationError):
            _wheel(tmp_path, platform=platform)

    @pytest.mark.parametrize("package", ["", "-r", "x y", "x==1", "../x"])
    def test_invalid_package(self, tmp_path, package):
        with pytest.raises(ValidationError):
            _wheel(tmp_path, package=package)

    @pytest.mark.parametrize("version", ["", "-1", "1 0", "1;x"])
    def test_invalid_version(self, tmp_path, version):
        with pytest.raises(ValidationError):
            _wheel(tmp_path, version=version)

    def test_required_fields(self, tmp_path):
        with pytest.raises(ValidationError):
            PYPIWheel(name="w", path=tmp_path, package="x", py_version="3.11")
        with pytest.raises(ValidationError):
            PYPIWheel(name="w", path=tmp_path, package="x", platform="any")


class TestFetch:
    def test_success(self, tmp_path, monkeypatch):
        _rec: list = []
        _name = "demo-1.2.3-cp311-cp311-manylinux2014_x86_64.whl"
        monkeypatch.setattr(IPip, "download", fake_download({_name: b"WHEEL"}, _rec))
        _w = _wheel(tmp_path, version="1.2.3")
        _content = _w.resolve()
        assert [_p.name for _p in _content.iterdir()] == [_name]
        assert (_content / _name).read_bytes() == b"WHEEL"
        assert json.loads(_w.metafile_path.read_text())["resolved"] == {
            "version": "1.2.3",
            "filename": _name,
        }
        assert _rec == [
            {
                "package": "demo",
                "version": "1.2.3",
                "flags": [
                    "--only-binary=:all:",
                    "--python-version",
                    "3.11",
                    "--platform",
                    "manylinux2014_x86_64",
                ],
            }
        ]

    def test_latest_version_taken_from_filename(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"demo-9.9.9-py3-none-any.whl": b""}))
        _w = _wheel(tmp_path)
        _w.resolve()
        assert json.loads(_w.metafile_path.read_text())["resolved"]["version"] == "9.9.9"

    def test_no_wheel(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({}))
        _w = _wheel(tmp_path)
        with pytest.raises(RuntimeError, match=r"Expected one wheel for demo, got: \[\]"):
            _w.resolve()
        assert siblings(_w.path) == []

    def test_multiple_wheels(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            IPip,
            "download",
            fake_download({"d-1-py3-none-any.whl": b"", "d-2-py3-none-any.whl": b""}),
        )
        _w = _wheel(tmp_path)
        with pytest.raises(RuntimeError, match="Expected one wheel"):
            _w.resolve()
        assert siblings(_w.path) == []

    def test_unparsable_wheel_name(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"weird.whl": b""}))
        _w = _wheel(tmp_path)
        with pytest.raises(RuntimeError, match="Failed to resolve wheel name") as _info:
            _w.resolve()
        assert isinstance(_info.value.__cause__, IndexError)
        assert siblings(_w.path) == []

    def test_resolve_wheel_version(self, tmp_path):
        _w = _wheel(tmp_path)
        assert _w._resolve_wheel_version(Path("a-1.0-py3-none-any.whl")) == "1.0"
        assert _w._resolve_wheel_version(Path("/x/y/a-2!3.0+l-py3-none-any.whl")) == "2!3.0+l"

    def test_pip_failure_propagates(self, tmp_path, monkeypatch):
        def _download(**kwargs):
            raise RuntimeError("pip download failed")

        monkeypatch.setattr(IPip, "download", staticmethod(_download))
        _w = _wheel(tmp_path)
        with pytest.raises(RuntimeError, match="pip download failed"):
            _w.resolve()
        assert siblings(_w.path) == []

    def test_reuse_does_not_download(self, tmp_path, monkeypatch):
        _rec: list = []
        monkeypatch.setattr(IPip, "download", fake_download({"d-1-py3-none-any.whl": b"w"}, _rec))
        _w = _wheel(tmp_path)
        _w.resolve()
        _w.resolve()
        assert len(_rec) == 1
