from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import ClassVar

from .path import IPath


class IPip:
    package_pattern: ClassVar[re.Pattern] = re.compile(
        r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$"
    )
    version_pattern: ClassVar[re.Pattern] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+!_-]*$")
    timeout: ClassVar[int] = 600

    @staticmethod
    def resolve_specification(
        package: str,
        version: str | None = None,
    ) -> str:
        if not package:
            raise ValueError("package must not be empty")
        if not IPip.package_pattern.fullmatch(package):
            raise ValueError(f"Invalid package: {package}")
        if version:
            if not IPip.version_pattern.fullmatch(version):
                raise ValueError(f"Invalid version: {version}")
        return f"{package}=={version}" if version else package

    @staticmethod
    def download(
        package: str,
        path: Path | str,
        version: str | None = None,
        flags: list[str] | None = None,
        timeout: int | None = None,
    ) -> list[Path]:
        _result: list[Path] = []
        _path: Path = IPath.resolve_dir(
            path=path,
            ensure=True,
        )
        _spec: str = IPip.resolve_specification(
            package=package,
            version=version,
        )
        _exe: str = sys.executable
        _timeout: int = IPip.timeout if timeout is None else timeout
        _cmd: list[str] = [
            _exe,
            "-m",
            "pip",
            "download",
            _spec,
            "--dest",
            str(_path),
            "--no-deps",
            "--disable-pip-version-check",
            "--quiet",
        ]
        if isinstance(flags, list) and flags:
            _cmd.extend(flags)

        try:
            subprocess.run(
                _cmd,
                check=True,
                capture_output=True,
                text=True,
                timeout=_timeout,
            )
        except subprocess.CalledProcessError as _err:
            _msg: str = f"pip download failed for {_spec}:\n{_err.stderr}"
            raise RuntimeError(_msg) from _err
        except subprocess.TimeoutExpired as _err:
            _msg: str = f"pip download timed out for {_spec}"
            raise RuntimeError(_msg) from _err

        for _file in _path.iterdir():
            if _file.is_file():
                _result.append(_file)
        return sorted(_result)
