from __future__ import annotations


class WorkspaceObjectError(Exception):
    """Base error for workspace objects."""

    pass


class DefinitionError(WorkspaceObjectError):
    """File content is not a valid Workspace definition."""

    pass


class DuplicateError(WorkspaceObjectError):
    """Two Workspaces share the same name or code."""

    pass


class NotFoundError(WorkspaceObjectError, KeyError):
    """Lookup by name or code found nothing."""

    pass
