from __future__ import annotations

import pytest
from pydantic import ValidationError

from kernel.bootstrap import BootstrapResult

_FIELDS = {
    "state_bucket": "ynt-prod-pulumi-state",
    "backend_url": "s3://ynt-prod-pulumi-state?endpoint=e&region=r",
    "created": True,
}


class TestBootstrapResult:
    def test_holds_given_values(self):
        _result = BootstrapResult(**_FIELDS)
        assert _result.model_dump() == _FIELDS

    @pytest.mark.parametrize("missing", list(_FIELDS))
    def test_every_field_is_required(self, missing):
        _fields = {k: v for k, v in _FIELDS.items() if k != missing}
        with pytest.raises(ValidationError):
            BootstrapResult(**_fields)

    def test_extra_field_is_rejected(self):
        with pytest.raises(ValidationError):
            BootstrapResult(**_FIELDS, secret="x")

    def test_is_frozen(self):
        _result = BootstrapResult(**_FIELDS)
        with pytest.raises(ValidationError):
            _result.created = False
