from __future__ import annotations

import pytest

from kernel.artifact.item import (
    ArtifactKind,
    GithubRepo,
    PYPICode,
    PYPIWheel,
)
from kernel.artifact.store.artifact import Artifact

_URL = "https://github.com/octo/demo"


class TestFromMapping:
    @pytest.mark.parametrize(
        ("data", "cls"),
        [
            ({"kind": "GITHUB_REPO", "name": "r", "url": _URL}, GithubRepo),
            ({"kind": "PYPI_CODE", "name": "c", "package": "demo"}, PYPICode),
            (
                {
                    "kind": "PYPI_WHEEL",
                    "name": "w",
                    "package": "demo",
                    "py_version": "3.11",
                    "platform": "win_amd64",
                },
                PYPIWheel,
            ),
        ],
    )
    def test_picks_class_by_kind(self, tmp_path, data, cls):
        _a = Artifact.from_mapping(data, tmp_path / "x")
        assert type(_a) is cls
        assert _a.path == (tmp_path / "x").resolve()

    def test_kind_is_case_insensitive(self, tmp_path):
        _a = Artifact.from_mapping({"kind": "pypi_code", "name": "c", "package": "demo"}, tmp_path)
        assert _a.kind is ArtifactKind.PYPI_CODE

    def test_accepts_enum_kind(self, tmp_path):
        _a = Artifact.from_mapping(
            {"kind": ArtifactKind.PYPI_CODE, "name": "c", "package": "demo"},
            tmp_path,
        )
        assert isinstance(_a, PYPICode)

    def test_roundtrips_to_mapping(self, tmp_path):
        _a = Artifact.from_mapping(
            {"kind": "GITHUB_REPO", "name": "r", "url": _URL, "ref": "v1"}, tmp_path
        )
        assert Artifact.from_mapping(_a.to_mapping(), tmp_path) == _a

    @pytest.mark.parametrize("kind", [None, 3, "NOPE", ""])
    def test_invalid_kind(self, tmp_path, kind):
        with pytest.raises(ValueError):
            Artifact.from_mapping({"kind": kind, "name": "c", "package": "demo"}, tmp_path)

    def test_missing_kind(self, tmp_path):
        with pytest.raises(ValueError):
            Artifact.from_mapping({"name": "c", "package": "demo"}, tmp_path)

    def test_fields_of_other_kind_rejected(self, tmp_path):
        with pytest.raises(ValueError):
            Artifact.from_mapping({"kind": "PYPI_CODE", "name": "c", "url": _URL}, tmp_path)

    def test_does_not_mutate_input(self, tmp_path):
        _data = {"kind": "pypi_code", "name": "c", "package": "demo"}
        Artifact.from_mapping(_data, tmp_path)
        assert _data == {"kind": "pypi_code", "name": "c", "package": "demo"}
