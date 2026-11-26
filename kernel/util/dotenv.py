from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values

from .path import IPath


class IDotenv:
    """
    Dotenv helpers: read a `.env` style file without touching `os.environ`.

    Methods:
    ----------
        read (dict[str, str]):
            e.g. `IDotenv.read("workspace/accounts/prod.env")`; empty dict if the
            file is missing; keys without `=` are skipped and `${VAR}` is not
            interpolated; raises `IsADirectoryError` if the path is a directory

    """

    @staticmethod
    def read(path: str | Path) -> dict[str, str]:
        _path: Path = IPath.resolve(path)
        _result: dict[str, str] = {}
        if not _path.exists():
            return {}
        if _path.is_dir():
            _msg: str = f"Dotenv path is a directory: {_path}"
            raise IsADirectoryError(_msg)
        _values = dotenv_values(_path, interpolate=False)
        for _k, _v in _values.items():
            if _v is not None:
                _result[_k] = _v
        return _result
