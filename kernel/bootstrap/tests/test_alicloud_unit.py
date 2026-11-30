from __future__ import annotations

import oss2
import pytest
from oss2 import exceptions as oss_exceptions

from kernel.bootstrap import AlicloudBootstrap, BootstrapError
from kernel.bootstrap.tests._helpers import make_context

_ENV = {
    "ALICLOUD_ACCESS_KEY": "ak",
    "ALICLOUD_SECRET_KEY": "sk",
}


class _Versioning:
    def __init__(self, status):
        self.status = status


class _FakeBucket:
    def __init__(self, exists: bool, versioning: str | None = None):
        self.exists = exists
        self.versioning = versioning
        self.calls: list[str] = []

    def get_bucket_info(self):
        if not self.exists:
            raise oss_exceptions.NoSuchBucket(404, {}, b"", {})

    def create_bucket(self, acl):
        assert acl == oss2.BUCKET_ACL_PRIVATE
        self.calls.append("create")
        self.exists = True

    def put_bucket_acl(self, acl):
        assert acl == oss2.BUCKET_ACL_PRIVATE
        self.calls.append("acl")

    def get_bucket_versioning(self):
        return _Versioning(self.versioning)

    def put_bucket_versioning(self, config):
        assert config.status == oss2.BUCKET_VERSIONING_ENABLE
        self.calls.append("versioning")
        self.versioning = config.status


def _bootstrapper(bucket: _FakeBucket, **kwargs) -> tuple[AlicloudBootstrap, list]:
    _seen: list = []

    def _factory(endpoint, name, access_key, secret_key):
        _seen.append((endpoint, name, access_key, secret_key))
        return bucket

    return AlicloudBootstrap(make_context(dotenv=_ENV, **kwargs), _factory), _seen


@pytest.fixture(autouse=True)
def _clean_environ(monkeypatch):
    for _key in _ENV:
        monkeypatch.delenv(_key, raising=False)


class TestEnsureStateBackend:
    def test_missing_bucket_is_created_private_and_versioned(self):
        _bucket = _FakeBucket(exists=False)
        _b, _seen = _bootstrapper(_bucket)
        _result = _b.ensure_state_backend()
        assert _bucket.calls == ["create", "versioning"]
        assert _result.created is True
        assert _seen == [("oss-cn-shanghai.aliyuncs.com", "ynt-prod-pulumi-state", "ak", "sk")]

    def test_existing_bucket_is_not_recreated(self):
        _bucket = _FakeBucket(exists=True, versioning="Enabled")
        _b, _ = _bootstrapper(_bucket)
        _result = _b.ensure_state_backend()
        assert "create" not in _bucket.calls
        assert _result.created is False

    def test_existing_bucket_without_versioning_gets_it_enabled(self):
        _bucket = _FakeBucket(exists=True, versioning=None)
        _b, _ = _bootstrapper(_bucket)
        _b.ensure_state_backend()
        assert _bucket.calls == ["acl", "versioning"]

    def test_second_run_changes_nothing_but_acl(self):
        _bucket = _FakeBucket(exists=False)
        _b, _ = _bootstrapper(_bucket)
        _b.ensure_state_backend()
        _bucket.calls.clear()
        assert _b.ensure_state_backend().created is False
        assert _bucket.calls == ["acl"]

    def test_backend_url(self):
        _b, _ = _bootstrapper(_FakeBucket(exists=True, versioning="Enabled"))
        assert _b.ensure_state_backend().backend_url == (
            "s3://ynt-prod-pulumi-state?endpoint=oss-cn-shanghai.aliyuncs.com&region=cn-shanghai"
        )

    @pytest.mark.parametrize("missing", list(_ENV))
    def test_missing_credential_raises(self, missing):
        _env = {k: v for k, v in _ENV.items() if k != missing}
        _b = AlicloudBootstrap(make_context(dotenv=_env), lambda *a: _FakeBucket(True))
        with pytest.raises(BootstrapError, match=missing):
            _b.ensure_state_backend()

    def test_credentials_fall_back_to_environment(self, monkeypatch):
        monkeypatch.setenv("ALICLOUD_ACCESS_KEY", "env-ak")
        monkeypatch.setenv("ALICLOUD_SECRET_KEY", "env-sk")
        _bucket = _FakeBucket(exists=True, versioning="Enabled")
        _seen: list = []

        def _factory(*args):
            _seen.append(args)
            return _bucket

        AlicloudBootstrap(make_context(), _factory).ensure_state_backend()
        assert _seen[0][2:] == ("env-ak", "env-sk")

    def test_dotenv_takes_priority_over_environment(self, monkeypatch):
        monkeypatch.setenv("ALICLOUD_ACCESS_KEY", "env-ak")
        monkeypatch.setenv("ALICLOUD_SECRET_KEY", "env-sk")
        _b, _seen = _bootstrapper(_FakeBucket(exists=True, versioning="Enabled"))
        _b.ensure_state_backend()
        assert _seen[0][2:] == ("ak", "sk")

    def test_oss_error_is_wrapped(self):
        class _Denied(_FakeBucket):
            def get_bucket_info(self):
                raise oss_exceptions.AccessDenied(403, {}, b"", {})

        _b, _ = _bootstrapper(_Denied(exists=True))
        with pytest.raises(BootstrapError, match="ynt-prod-pulumi-state"):
            _b.ensure_state_backend()

    def test_versioning_error_is_wrapped(self):
        class _Denied(_FakeBucket):
            def get_bucket_versioning(self):
                raise oss_exceptions.AccessDenied(403, {}, b"", {})

        _b, _ = _bootstrapper(_Denied(exists=True))
        with pytest.raises(BootstrapError, match="ynt-prod-pulumi-state"):
            _b.ensure_state_backend()

    def test_missing_credential_message_names_dotenv_path(self):
        _b = AlicloudBootstrap(make_context(), lambda *a: _FakeBucket(True))
        with pytest.raises(BootstrapError, match="ALICLOUD_ACCESS_KEY missing in"):
            _b.ensure_state_backend()

    def test_state_bucket_override_is_used(self):
        _b, _seen = _bootstrapper(
            _FakeBucket(exists=True, versioning="Enabled"),
            account={"bootstrap": {"state_bucket": "custom"}},
        )
        _result = _b.ensure_state_backend()
        assert _seen[0][1] == "custom"
        assert _result.state_bucket == "custom"


class TestDefaultBucketFactory:
    def test_builds_oss_bucket_for_https_endpoint(self):
        _b = AlicloudBootstrap(make_context(dotenv=_ENV))
        _bucket = _b._bucket_factory("oss-cn-shanghai.aliyuncs.com", "name", "ak", "sk")
        assert isinstance(_bucket, oss2.Bucket)
        assert _bucket.bucket_name == "name"
        assert _bucket.endpoint == "https://oss-cn-shanghai.aliyuncs.com"


class TestBackendEnv:
    def test_url_and_credentials(self):
        _b = AlicloudBootstrap(make_context(dotenv=_ENV))
        assert _b.backend_env == {
            "PULUMI_BACKEND_URL": (
                "s3://ynt-prod-pulumi-state?endpoint=oss-cn-shanghai.aliyuncs.com&region=cn-shanghai"
            ),
            "AWS_ACCESS_KEY_ID": "ak",
            "AWS_SECRET_ACCESS_KEY": "sk",
        }

    def test_url_needs_no_credentials(self):
        assert AlicloudBootstrap(make_context()).backend_url.startswith(
            "s3://ynt-prod-pulumi-state"
        )

    def test_missing_credential_raises(self):
        with pytest.raises(BootstrapError, match="ALICLOUD_ACCESS_KEY"):
            AlicloudBootstrap(make_context()).backend_env
