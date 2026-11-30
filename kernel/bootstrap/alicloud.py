from __future__ import annotations

from typing import Any, Callable

import oss2
from oss2 import exceptions as oss_exceptions

from kernel.util.environ import IEnviron

from ._errors import BootstrapError
from .bootstrap import Bootstrap, BootstrapResult
from .context import BootstrapContext

# Builds an OSS bucket client from (endpoint, bucket name, access key, secret key)
# can be a custom function returning an OSS bucket client
BucketFactory = Callable[[str, str, str, str], Any]


class AlicloudBootstrap(Bootstrap):
    """
    Bootstrap of an Alibaba Cloud account; credentials are `ALICLOUD_ACCESS_KEY`
    and `ALICLOUD_SECRET_KEY`, taken from `context.dotenv` first and then from the
    process environment.

    Args:
    ----------
        context (BootstrapContext):
            Account being bootstrapped
        bucket_factory (BucketFactory | None):
            Builds the OSS bucket client, default is `oss2.Bucket`; replaced in tests

    """

    def __init__(
        self,
        context: BootstrapContext,
        bucket_factory: BucketFactory | None = None,
    ):
        super().__init__(context)
        self._bucket_factory: BucketFactory = bucket_factory or self._oss_bucket

    @property
    def _endpoint(self) -> str:
        return f"oss-{self.context.region}.aliyuncs.com"

    @property
    def backend_url(self) -> str:
        _ctx: BootstrapContext = self.context
        return f"s3://{_ctx.state_bucket}?endpoint={self._endpoint}&region={_ctx.region}"

    @property
    def backend_env(self) -> dict[str, str]:
        # Pulumi reaches OSS through its S3 backend, which reads the AWS variables
        return {
            "PULUMI_BACKEND_URL": self.backend_url,
            "AWS_ACCESS_KEY_ID": self._credential("ALICLOUD_ACCESS_KEY"),
            "AWS_SECRET_ACCESS_KEY": self._credential("ALICLOUD_SECRET_KEY"),
        }

    def ensure_state_backend(self) -> BootstrapResult:
        _ctx: BootstrapContext = self.context
        _endpoint: str = self._endpoint
        _access_key: str = self._credential("ALICLOUD_ACCESS_KEY")
        _secret_key: str = self._credential("ALICLOUD_SECRET_KEY")
        _bucket = self._bucket_factory(
            _endpoint,
            _ctx.state_bucket,
            _access_key,
            _secret_key,
        )
        try:
            _created: bool = self._ensure_bucket(_bucket)
            self._ensure_versioning(_bucket)
        except oss_exceptions.OssError as e:
            _msg: str = f"OSS bucket '{_ctx.state_bucket}' failed: {e}"
            raise BootstrapError(_msg) from e

        return BootstrapResult(
            state_bucket=_ctx.state_bucket,
            backend_url=self.backend_url,
            created=_created,
        )

    def _credential(
        self,
        key: str,
    ) -> str:
        _value: str | None = self.context.dotenv.get(key) or IEnviron.get(key)
        if not _value:
            _path = self.context.account.dotenv_path
            _msg: str = f"{key} missing in {_path} and the environment"
            raise BootstrapError(_msg)
        else:
            return _value

    def _oss_bucket(
        self,
        endpoint: str,
        name: str,
        access_key: str,
        secret_key: str,
    ) -> oss2.Bucket:
        return oss2.Bucket(
            oss2.Auth(access_key, secret_key),
            f"https://{endpoint}",
            name,
        )

    def _ensure_bucket(
        self,
        bucket: Any,
    ) -> bool:
        try:
            bucket.get_bucket_info()
        except oss_exceptions.NoSuchBucket:
            bucket.create_bucket(oss2.BUCKET_ACL_PRIVATE)
            return True
        # Keep an existing bucket private as well
        bucket.put_bucket_acl(oss2.BUCKET_ACL_PRIVATE)
        return False

    def _ensure_versioning(
        self,
        bucket: Any,
    ) -> None:
        if bucket.get_bucket_versioning().status == oss2.BUCKET_VERSIONING_ENABLE:
            return
        _config = oss2.models.BucketVersioningConfig(oss2.BUCKET_VERSIONING_ENABLE)
        bucket.put_bucket_versioning(_config)
