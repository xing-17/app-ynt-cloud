from __future__ import annotations

import tarfile

import pytest
from pydantic import ValidationError

from kernel.package.item import PackageItemKey, PackageItemKind, PYPICode
from kernel.util.pip import IPip

from ._helpers import fake_download, make_dest, make_targz, make_zip


def _code(**kwargs) -> PYPICode:
    kwargs.setdefault("package", "demo")
    return PYPICode(name="c", **kwargs)


class TestValidation:
    def test_defaults(self):
        _c = _code()
        assert _c.kind is PackageItemKind.PYPI_CODE
        assert _c.version is None

    @pytest.mark.parametrize("package", ["a", "six", "zope.interface", "a-b_c", "pkg2"])
    def test_valid_package(self, package):
        assert _code(package=package).package == package

    @pytest.mark.parametrize(
        "package", ["", "-r", ".x", "x-", "x y", "x;y", "x==1", "../x", "https://e/x", "x\n"]
    )
    def test_invalid_package(self, package):
        with pytest.raises(ValidationError):
            _code(package=package)

    @pytest.mark.parametrize("version", ["1", "1.0.0", "1.0rc1", "1!2.0", "1.0+local"])
    def test_valid_version(self, version):
        assert _code(version=version).version == version

    @pytest.mark.parametrize("version", ["", "-1", "--pre", "1 0", "1;x", "1.0\n"])
    def test_invalid_version(self, version):
        with pytest.raises(ValidationError):
            _code(version=version)

    def test_package_required(self):
        with pytest.raises(ValidationError):
            PYPICode(name="c")


class TestRoundTrip:
    def test_key(self):
        assert _code().key == PackageItemKey(name="c", kind="pypi_code")

    def test_dump_has_only_the_description(self):
        assert _code(version="1.0").model_dump(mode="json") == {
            "name": "c",
            "kind": "pypi_code",
            "package": "demo",
            "version": "1.0",
        }

    def test_from_mapping_inverts_dump(self):
        _c = _code(version="1.0")
        assert PYPICode.from_mapping(_c.model_dump(mode="json")) == _c

    def test_kind_spelling_in_mapping(self):
        _c = PYPICode.from_mapping({"name": "c", "kind": "PYPI_CODE", "package": "demo"})
        assert _c.kind is PackageItemKind.PYPI_CODE


class TestFetch:
    def test_targz_with_top_dir_is_flattened(self, tmp_path, monkeypatch):
        _archive = make_targz({"demo-1.2.3/setup.py": "S", "demo-1.2.3/demo/__init__.py": "I"})
        _rec: list = []
        monkeypatch.setattr(IPip, "download", fake_download({"demo-1.2.3.tar.gz": _archive}, _rec))
        _dest = make_dest(tmp_path)
        _resolved = _code(version="1.2.3").fetch(_dest)
        assert (_dest / "setup.py").read_text() == "S"
        assert (_dest / "demo" / "__init__.py").read_text() == "I"
        assert not (_dest / "demo-1.2.3").exists()
        assert _rec == [{"package": "demo", "version": "1.2.3", "flags": ["--no-binary=:all:"]}]
        assert _resolved == {"version": "1.2.3", "filename": "demo-1.2.3.tar.gz"}

    def test_zip_with_top_dir(self, tmp_path, monkeypatch):
        _archive = make_zip({"demo-0.1/setup.py": "S", "demo-0.1/pkg/m.py": "M"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-0.1.zip": _archive}))
        _dest = make_dest(tmp_path)
        _resolved = _code().fetch(_dest)
        assert (_dest / "setup.py").read_text() == "S"
        assert (_dest / "pkg" / "m.py").read_text() == "M"
        assert _resolved == {"version": "0.1", "filename": "demo-0.1.zip"}

    def test_archive_without_single_top_dir_is_kept_as_is(self, tmp_path, monkeypatch):
        _archive = make_targz({"a.txt": "A", "b.txt": "B"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-2.0.tar.gz": _archive}))
        _dest = make_dest(tmp_path)
        _code().fetch(_dest)
        assert sorted(_p.name for _p in _dest.iterdir()) == ["a.txt", "b.txt"]

    def test_single_top_level_file_is_kept(self, tmp_path, monkeypatch):
        _archive = make_targz({"only.txt": "x"})
        monkeypatch.setattr(IPip, "download", fake_download({"demo-2.0.tar.gz": _archive}))
        _dest = make_dest(tmp_path)
        _code().fetch(_dest)
        assert (_dest / "only.txt").read_text() == "x"

    def test_version_parsed_from_hyphenated_name(self, tmp_path, monkeypatch):
        _archive = make_targz({"my-pkg-3.4/x": "x"})
        monkeypatch.setattr(IPip, "download", fake_download({"my-pkg-3.4.tar.gz": _archive}))
        _resolved = _code(package="my-pkg").fetch(make_dest(tmp_path))
        assert _resolved["version"] == "3.4"

    @pytest.mark.parametrize(
        ("filename", "mode"),
        [("d-1.0.tar.bz2", "w:bz2"), ("d-1.0.tgz", "w:gz")],
    )
    def test_other_tar_suffixes(self, tmp_path, monkeypatch, filename, mode):
        _data = make_targz({"d-1.0/f": "f"}, mode=mode)
        monkeypatch.setattr(IPip, "download", fake_download({filename: _data}))
        _dest = make_dest(tmp_path)
        _resolved = _code().fetch(_dest)
        assert (_dest / "f").read_text() == "f"
        assert _resolved["version"] == "1.0"

    def test_no_archive(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({}))
        with pytest.raises(RuntimeError, match=r"Expected one sdist for demo, got: \[\]"):
            _code().fetch(make_dest(tmp_path))

    def test_multiple_archives(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": b"", "d-2.tar.gz": b""}))
        with pytest.raises(RuntimeError, match=r"Expected one sdist.*d-1.tar.gz.*d-2.tar.gz"):
            _code().fetch(make_dest(tmp_path))

    def test_corrupt_archive(self, tmp_path, monkeypatch):
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": b"not a tar"}))
        with pytest.raises(tarfile.TarError):
            _code().fetch(make_dest(tmp_path))

    def test_path_traversal_in_tar_is_blocked(self, tmp_path, monkeypatch):
        _archive = make_targz({"../evil.txt": "x", "d-1/ok": "ok"})
        monkeypatch.setattr(IPip, "download", fake_download({"d-1.tar.gz": _archive}))
        _dest = make_dest(tmp_path)
        with pytest.raises(tarfile.TarError):
            _code().fetch(_dest)
        assert not (tmp_path / "evil.txt").exists()
        assert not (_dest / "evil.txt").exists()

    def test_pip_failure_propagates(self, tmp_path, monkeypatch):
        def _download(**kwargs):
            raise RuntimeError("pip download failed")

        monkeypatch.setattr(IPip, "download", staticmethod(_download))
        with pytest.raises(RuntimeError, match="pip download failed"):
            _code().fetch(make_dest(tmp_path))

    def test_extract_creates_dest(self, tmp_path):
        _zip = tmp_path / "x.zip"
        _zip.write_bytes(make_zip({"a/b.txt": "B"}))
        _dest = tmp_path / "out" / "nested"
        _code()._extract(_zip, _dest)
        assert (_dest / "a" / "b.txt").read_text() == "B"
