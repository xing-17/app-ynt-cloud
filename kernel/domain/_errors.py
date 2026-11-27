from __future__ import annotations


class DomainObjectError(Exception):
    """Base error for domain objects."""

    pass


class DefinitionError(DomainObjectError):
    """File content is not a valid domain object definition."""

    pass


class DuplicateError(DomainObjectError):
    """Two domain objects share the same name or code."""

    pass


class NotFoundError(DomainObjectError, KeyError):
    """Lookup by name or code found nothing."""

    pass


class DependencyCycleError(DomainObjectError):
    """Module `depends_on` entries form a cycle."""

    pass
