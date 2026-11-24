from __future__ import annotations

import pytest

from kernel.domain import (
    DefinitionError,
    DomainObjectError,
    DuplicateError,
    NotFoundError,
)


class TestErrorHierarchy:
    @pytest.mark.parametrize(
        "error",
        [DefinitionError, DuplicateError, NotFoundError],
    )
    def test_subclasses_derive_from_domain_object_error(self, error):
        assert issubclass(error, DomainObjectError)

    def test_not_found_error_is_also_key_error(self):
        assert issubclass(NotFoundError, KeyError)

    def test_not_found_error_can_be_caught_as_key_error(self):
        with pytest.raises(KeyError):
            raise NotFoundError("missing")

    def test_base_error_is_plain_exception(self):
        assert issubclass(DomainObjectError, Exception)
        assert not issubclass(DomainObjectError, KeyError)
