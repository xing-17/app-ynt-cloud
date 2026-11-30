from __future__ import annotations


class ModuleRuntimeError(Exception):
    """Base error for module outputs and upstream access."""

    pass


class OutputError(ModuleRuntimeError, ValueError):
    """A module returned an invalid output key or value."""

    pass


class UpstreamError(ModuleRuntimeError, KeyError):
    """A module read an upstream module or output that is not available."""

    pass


class StackNameError(ModuleRuntimeError, ValueError):
    """The running Pulumi stack is not named as the workspace derives it."""

    pass


class ProjectNameError(ModuleRuntimeError, ValueError):
    """The running Pulumi project is not the one the module belongs to."""

    pass


class RegionError(ModuleRuntimeError, ValueError):
    """The provider region in stack config differs from the account's region."""

    pass


class ModuleLoadError(ModuleRuntimeError):
    """`module.py` is missing or does not follow the module convention."""

    pass
