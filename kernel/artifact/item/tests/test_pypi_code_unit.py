from __future__ import annotations

import json
import tarfile

import pytest
from pydantic import ValidationError

from kernel.artifact.item import ArtifactKind, PYPICode
from kernel.util.pip import IPip

from ._helpers import fake_download, make_targz, make_zip, siblings


def _code(tmp_path, **kwargs) -> PYPICode:
    kwargs.setdefault("package", "demo")
    return PYPICode(name="c", path=tmp_path / "root" / "c", **kwargs)


class TestValidation:
    def test_defaults(self, tmp_path):
        _c = _code(tmp_path)
        assert _c.kind is ArtifactKind.PYPI_CODE
        assert _c.version is None

    @pytest.mark.parametrize("package", ["a", "six", "zope.interface", "a-b_c", "pkg2"])
    def test_valid_package(self, tmp_path, package):
        assert _code(tmp_path, package=package).package == package

    @pytest.mark.parametrize(
        "package", ["", "-r", ".x", "x-", "x y", "x;y", "x==1", "../x", "https://e/x", "x\n"]
    )
    def test_invalid_package(self, tmp_path, package):
        with pytest.raises(ValidationError):
            _code(tmp_path, package=package)

    @pytest.mark.parametrize("version", ["1", "1.0.0", "1.0rc1", "1!2.0", "1.0+local"])
    def test_valid_version(self, tmp_path, version):
        assert _code(tmp_path, version=version).version == version

    @pytest.mark.parametrize("version", ["", "-1", "--pre", "1 0", "1;x", "1.0\n"])
    def test_invalid_version(self, tmp_path, version):
        with pytest.raises(ValidationError):
            _code(tmp_path, version=version)

    def test_package_required(self, tmp_path):
        with pytest.raises(ValidationError):
            PYPICode(name="c", path=tmp_path)


class TestFetch:
    def test_targz_with_top_dir_is_flattened(self, tmp_path, monkeypatch):
        _archive = make_targz({"demo-1.2.3/setup.py": "S", "demo-1.2.3/demo/__init__.py": "I"})
        _rec: list = []
        monkeypatch.setattr(IPip, "download", fake_download({"demo-1.2.3.tar.gz": _archive}, _rec))
        _c = _code(tmp_path, version="1.2.3")
        _content = _c.resolve()
        assert (_content / "setup.py").read_text() == "S"
        assert (_content / "demo" / "__init__.py").read_text() == "I"
        assert not (_content / "demo-1.2.3").exists()
        assert _rec == [{"package": "demo", "version": "1.2.3", "flags": ["--no-binary=:all:"]}]
        assert json.loads(_c.metafile_path.read_text())["resolved"] == {
            "version": "1.2.3",
            "filename": "demo-1.2.3.tar.gz",
        }

    def test_zip_with_top_dir(self, tmp_path, monkeypatch):
        _archive = make_zip({"demo-0.1/setup.py": "S", "demo-0.1/pkg/m.py": "M"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-0.1.zip": _archive}))
        _c = _code(tmp_path)
        _content = _c.resolve()
        assert (_content / "setup.py").read_text() == "S"
        assert (_content / "pkg" / "m.py").read_text() == "M"
        assert json.loads(_c.metafile_path.read_text())["resolved"] == {
            "version": "0.1",
            "filename": "demo-0.1.zip",
        }

    def test_archive_without_single_top_dir_is_kept_as_is(self, tmp_path, monkeypatch):
        _archive = make_targz({"a.txt": "A", "b.txt": "B"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-2.0.tar.gz": _archive}))
        _content = _code(tmp_path).resolve()
        assert sorted(_p.name for _p in _content.iterdir()) == ["a.txt", "b.txt"]

    def test_single_top_level_file_is_kept(self, tmp_path, monkeypatch):
        _archive = make_targz({"only.txt": "x"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-2.0.tar.gz": _archive}))
        assert (_code(tmp_path).resolve() / "only.txt").read_text() == "x"

    def test_version_parsed_from_hyphenated_name(self, tmp_path, monkeypatch):
        _archive = make_targz({"my-pkg-3.4/x": "x"})
        monkeypatch.setattr(IPip, "download", fake_download({"my-pkg-3.4.tar.gz": _archive}))
        _c = _code(tmp_path, package="my-pkg")
        _c.resolve()
        assert json.loads(_c.metafile_path.read_text())["resolved"]["version"] == "3.4"

    @pytest.mark.parametrize(
        ("filename", "mode"),
        [("d-1.0.tar.bz2", "w:bz2"), ("d-1.0.tgz", "w:gz")],
    )
    def test_other_tar_suffixes(self, tmp_path, monkeypatch, filename, mode):
        _data = make_targz({"d-1.0/f": "f"}, mode=mode)
        monkeypatch.setattr(IPip, "download", fake_download({filename: _data}))
        _c = _code(tmp_path)
        assert (_c.resolve() / "f").read_text() == "f"
        assert json.loads(_c.metafile_path.read_text())["resolved"]["version"] == "1.0"

    def test_no_archive(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({}))
        _c = _code(tmp_path)
        with pytest.raises(RuntimeError, match=r"Expected one sdist for demo, got: \[\]"):
            _c.resolve()
        assert siblings(_c.path) == []

    def test_multiple_archives(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": b"", "d-2.tar.gz": b""}))
        _c = _code(tmp_path)
        with pytest.raises(RuntimeError, match=r"Expected one sdist.*d-1.tar.gz.*d-2.tar.gz"):
            _c.resolve()
        assert siblings(_c.path) == []

    def test_corrupt_archive_leaves_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": b"not a tar"}))
        _c = _code(tmp_path)
        with pytest.raises(tarfile.TarError):
            _c.resolve()
        assert siblings(_c.path) == []

    def test_path_traversal_in_tar_is_blocked(self, tmp_path, monkeypatch):
        _archive = make_targz({"../evil.txt": "x", "d-1/ok": "ok"})
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": _archive}))
        _c = _code(tmp_path)
        with pytest.raises(tarfile.TarError):
            _c.resolve()
        assert not (tmp_path / "evil.txt").exists()
        assert not (tmp_path / "root" / "evil.txt").exists()

    def test_pip_failure_propagates(self, tmp_path, monkeypatch):
        def _download(**kwargs):
            raise RuntimeError("pip download failed")

        monkeypatch.setattr(IPip, "download", staticmethod(_download))
        _c = _code(tmp_path)
        with pytest.raises(RuntimeError, match="pip download failed"):
            _c.resolve()
        assert siblings(_c.path) == []

    def test_extract_creates_dest(self, tmp_path):
        _zip = tmp_path / "x.zip"
        _zip.write_bytes(make_zip({"a/b.txt": "B"}))
        _dest = tmp_path / "out" / "nested"
        _code(tmp_path)._extract(_zip, _dest)
        assert (_dest / "a" / "b.txt").read_text() == "B"
