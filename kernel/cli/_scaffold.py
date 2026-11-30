from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

import yaml

from kernel.domain import DefinitionError, DuplicateError
from kernel.workspace import Workspace

# Doubles as the Pulumi project name and the uv project name
_CODE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9_-]*$")

_MODULE_PY: str = """from __future__ import annotations

from typing import Any, Mapping

import pulumi

from kernel.runtime import ModuleContext, Upstream


def build(
    context: ModuleContext,
    upstream: Upstream,
) -> Mapping[str, pulumi.Input[Any]]:
    return {}
"""

_MAIN_PY: str = """from kernel.runtime import run

run()
"""

_PYPROJECT: str = """[project]
name = "{code}"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "app-ynt-cloud",
]

[tool.uv]
package = false

[tool.uv.sources]
app-ynt-cloud = {{ workspace = true }}
"""


def _dump(data: dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def scaffold_module(
    workspace: Workspace,
    code: str,
    name: str | None = None,
    description: str = "",
    depends_on: Sequence[str] = (),
) -> Path:
    """
    Write a skeleton module under `<workspace>/modules/<code>` and return its directory.

    Checks everything before writing, so a failure leaves nothing behind. No cycle check is
    needed: a new module has no dependents yet. `Pulumi.<stack>.yaml` is left to `pulumi stack init`.

    Raises DefinitionError for an invalid code, DuplicateError if the code or directory is
    taken, NotFoundError if a `depends_on` code is unknown.

    """
    if not _CODE.fullmatch(code):
        raise DefinitionError(
            f"Invalid module code '{code}': use lowercase letters, digits, '-' or '_', "
            "starting with a letter"
        )
    if any(_m.code == code for _m in workspace.modules):
        raise DuplicateError(f"Module already exists: '{code}'")
    _path: Path = workspace.modules_path / code
    if _path.exists():
        raise DuplicateError(f"Path already exists: {_path}")
    for _dep in depends_on:
        workspace.get_module(_dep)

    _module: dict[str, Any] = {"name": name or code, "code": code}
    if description:
        _module["description"] = description
    if depends_on:
        _module["depends_on"] = list(dict.fromkeys(depends_on))
    _module["tags"] = {"module_code": code}

    _files: dict[str, str] = {
        "module.yml": _dump({"module": _module}),
        "module.py": _MODULE_PY,
        "__main__.py": _MAIN_PY,
        "module.env": "",
        "Pulumi.yaml": _dump(
            {
                "name": code,
                "description": description or f"{code} module",
                "runtime": {"name": "python", "options": {"toolchain": "uv"}},
            }
        ),
        "pyproject.toml": _PYPROJECT.format(code=code),
        "components/__init__.py": "",
    }
    for _file, _content in _files.items():
        _target: Path = _path / _file
        _target.parent.mkdir(parents=True, exist_ok=True)
        _target.write_text(_content, encoding="utf-8")
    return _path
