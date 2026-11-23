from __future__ import annotations

from pathlib import Path


class IPath:
    """
    Path helpers: expand `~` and resolve to an absolute path.

    `resolve_file` and `resolve_dir` additionally support two opt-in flags,
    `check` and `ensure`; when both are set, `check` runs first and so raises
    before `ensure` can create anything.

    Methods:
    ----------
        resolve (Path):
            e.g. `IPath.resolve("~/data")`
        resolve_file (Path):
            e.g. `IPath.resolve_file("a.txt", ensure=True)`; `check=True` raises
            `FileNotFoundError` if it is not an existing file, `ensure=True`
            touches a missing file
        resolve_dir (Path):
            e.g. `IPath.resolve_dir("out", ensure=True)`; `check=True` raises
            `FileNotFoundError` if it is not an existing directory, `ensure=True`
            creates a missing directory with its parents

    """

    @staticmethod
    def resolve(path: str | Path) -> Path:
        return Path(path).expanduser().resolve()

    @staticmethod
    def resolve_file(
        path: str | Path,
        check: bool = False,
        ensure: bool = False,
    ) -> Path:
        _path: Path = Path(path).expanduser().resolve()
        if check and not _path.is_file():
            raise FileNotFoundError(f"File not found: {_path}")
        if ensure and not _path.exists():
            _path.touch()
        return _path

    @staticmethod
    def resolve_dir(
        path: str | Path,
        check: bool = False,
        ensure: bool = False,
    ) -> Path:
        _path: Path = Path(path).expanduser().resolve()
        if check and not _path.is_dir():
            raise FileNotFoundError(f"Directory not found: {_path}")
        if ensure and not _path.exists():
            _path.mkdir(parents=True, exist_ok=True)
        return _path
