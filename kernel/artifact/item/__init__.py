from __future__ import annotations

from ._common import ArtifactKind, BaseArtifact
from .github_repo import GithubRepo
from .pypi_code import PYPICode
from .pypi_wheel import PYPIWheel

__all__ = [
    "ArtifactKind",
    "BaseArtifact",
    "GithubRepo",
    "PYPICode",
    "PYPIWheel",
]

# PyPI wheel（预编译）	要区分	文件名里的 tag（cp311、manylinux...）绑定了解释器和平台。
# 由源码构建出的 wheel	要区分	如果含 C 扩展，构建产物就绑定了构建时的 target。
# PyPI sdist	不用区分	它只是源码压缩包，与 target 无关。
# GitHub 源码	不用区分	它同样只是源码。
