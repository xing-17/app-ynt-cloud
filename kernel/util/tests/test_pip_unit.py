from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from kernel.util import pip as pip_module
from kernel.util.pip import IPip


class TestResolveSpecification:
    def test_package_only(self):
        assert IPip.resolve_specification("requests") == "requests"

    def test_package_with_version(self):
        assert IPip.resolve_specification("requests", "2.31.0") == "requests==2.31.0"

    @pytest.mark.parametrize("version", [None, ""])
    def test_missing_version_is_ignored(self, version):
        assert IPip.resolve_specification("requests", version) == "requests"

    @pytest.mark.parametrize(
        "package", ["a", "numpy", "typing_extensions", "zope.interface", "a-b_c.d", "pkg2"]
    )
    def test_valid_package(self, package):
        assert IPip.resolve_specification(package) == package

    @pytest.mark.parametrize(
        "version", ["1", "1.0.0", "1.0.0rc1", "1!2.0", "1.0+local", "2.0_post1"]
    )
    def test_valid_version(self, version):
        assert IPip.resolve_specification("pkg", version) == f"pkg=={version}"

    def test_empty_package_raises(self):
        with pytest.raises(ValueError, match="must not be empty"):
            IPip.resolve_specification("")

    @pytest.mark.parametrize(
        "package",
        [
            "-r",
            "--index-url=http://evil",
            "-e.",
            ".pkg",
            "pkg-",
            "pkg.",
            "pkg name",
            "pkg;rm",
            "pkg==1.0",
            "pkg>=1",
            "../pkg",
            "https://evil/pkg.whl",
            "pkg\n",
        ],
    )
    def test_invalid_package_raises(self, package):
        with pytest.raises(ValueError, match="Invalid package"):
            IPip.resolve_specification(package)

    @pytest.mark.parametrize(
        "version",
        ["-1", "--pre", ".1", "1 0", "1.0;x", "1.0,2.0", "1.0\n", "1.0=="],
    )
    def test_invalid_version_raises(self, version):
        with pytest.raises(ValueError, match="Invalid version"):
            IPip.resolve_specification("pkg", version)


class _FakeRun:
    """Stand-in for `subprocess.run` that records calls and can create files or raise."""

    def __init__(self, files: list[str] | None = None, error: Exception | None = None):
        self.files = files or []
        self.error = error
        self.calls: list[tuple[list[str], dict]] = []

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        if self.error is not None:
            raise self.error
        _dest = Path(cmd[cmd.index("--dest") + 1])
        for _name in self.files:
            (_dest / _name).write_text("x")
        return subprocess.CompletedProcess(cmd, 0, "", "")


@pytest.fixture
def fake_run(monkeypatch):
    _fake = _FakeRun()
    monkeypatch.setattr(pip_module.subprocess, "run", _fake)
    return _fake


class TestDownload:
    def test_builds_command(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests", version="2.31.0")
        _cmd, _ = fake_run.calls[0]
        assert _cmd == [
            sys.executable,
            "-m",
            "pip",
            "download",
            "requests==2.31.0",
            "--dest",
            str(tmp_path.resolve()),
            "--no-deps",
            "--disable-pip-version-check",
            "--quiet",
        ]

    def test_without_version_uses_bare_package(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests")
        assert fake_run.calls[0][0][4] == "requests"

    def test_flags_are_appended(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests", flags=["--index-url", "https://x/simple"])
        assert fake_run.calls[0][0][-2:] == ["--index-url", "https://x/simple"]

    @pytest.mark.parametrize("flags", [None, []])
    def test_empty_flags_add_nothing(self, tmp_path, fake_run, flags):
        IPip.download(path=tmp_path, package="requests", flags=flags)
        assert fake_run.calls[0][0][-1] == "--quiet"

    def test_subprocess_options(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests")
        _kwargs = fake_run.calls[0][1]
        assert _kwargs["check"] is True
        assert _kwargs["capture_output"] is True
        assert _kwargs["text"] is True

    def test_uses_default_timeout(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests")
        assert fake_run.calls[0][1]["timeout"] == IPip.timeout

    def test_uses_class_timeout_override(self, tmp_path, fake_run, monkeypatch):
        monkeypatch.setattr(IPip, "timeout", 5)
        IPip.download(path=tmp_path, package="requests")
        assert fake_run.calls[0][1]["timeout"] == 5

    def test_explicit_timeout_wins(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests", timeout=7)
        assert fake_run.calls[0][1]["timeout"] == 7

    def test_zero_timeout_is_not_treated_as_default(self, tmp_path, fake_run):
        IPip.download(path=tmp_path, package="requests", timeout=0)
        assert fake_run.calls[0][1]["timeout"] == 0

    def test_creates_missing_directory(self, tmp_path, fake_run):
        _dest = tmp_path / "a" / "b"
        IPip.download(path=_dest, package="requests")
        assert _dest.is_dir()

    def test_accepts_str_path(self, tmp_path, fake_run):
        IPip.download(path=str(tmp_path), package="requests")
        assert fake_run.calls[0][0][fake_run.calls[0][0].index("--dest") + 1] == str(
            tmp_path.resolve()
        )

    def test_returns_sorted_files(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(files=["b.whl", "a.whl"]))
        _result = IPip.download(path=tmp_path, package="requests")
        assert _result == [(tmp_path / "a.whl").resolve(), (tmp_path / "b.whl").resolve()]

    def test_returns_only_files(self, tmp_path, monkeypatch):
        (tmp_path / "subdir").mkdir()
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(files=["a.whl"]))
        _result = IPip.download(path=tmp_path, package="requests")
        assert [_p.name for _p in _result] == ["a.whl"]

    def test_returns_preexisting_files_too(self, tmp_path, monkeypatch):
        (tmp_path / "old.whl").write_text("x")
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(files=["new.whl"]))
        _result = IPip.download(path=tmp_path, package="requests")
        assert [_p.name for _p in _result] == ["new.whl", "old.whl"]

    def test_empty_result_when_nothing_downloaded(self, tmp_path, fake_run):
        assert IPip.download(path=tmp_path, package="requests") == []

    @pytest.mark.parametrize("package", ["", "-r", "pkg name"])
    def test_invalid_package_raises_before_running(self, tmp_path, fake_run, package):
        with pytest.raises(ValueError):
            IPip.download(path=tmp_path, package=package)
        assert fake_run.calls == []

    def test_invalid_version_raises_before_running(self, tmp_path, fake_run):
        with pytest.raises(ValueError, match="Invalid version"):
            IPip.download(path=tmp_path, package="requests", version="--pre")
        assert fake_run.calls == []

    def test_pip_failure_becomes_runtime_error(self, tmp_path, monkeypatch):
        _err = subprocess.CalledProcessError(1, ["pip"], stderr="No matching distribution")
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(error=_err))
        with pytest.raises(RuntimeError, match="pip download failed for requests") as _info:
            IPip.download(path=tmp_path, package="requests")
        assert "No matching distribution" in str(_info.value)
        assert _info.value.__cause__ is _err

    def test_timeout_becomes_runtime_error(self, tmp_path, monkeypatch):
        _err = subprocess.TimeoutExpired(["pip"], 1)
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(error=_err))
        with pytest.raises(RuntimeError, match="timed out for requests==1.0") as _info:
            IPip.download(path=tmp_path, package="requests", version="1.0")
        assert _info.value.__cause__ is _err

    def test_unexpected_error_is_not_swallowed(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pip_module.subprocess, "run", _FakeRun(error=OSError("boom")))
        with pytest.raises(OSError, match="boom"):
            IPip.download(path=tmp_path, package="requests")
