from __future__ import annotations

from kernel.bootstrap import BootstrapContext
from kernel.domain import Account, Platform


def make_context(
    platform: dict | None = None,
    account: dict | None = None,
    dotenv: dict[str, str] | None = None,
) -> BootstrapContext:
    _platform = Platform(**{"code": "ynt", **(platform or {})})
    _account = Account(
        **{
            "code": "prod",
            "provider": "alicloud",
            "account": "1234",
            "region": "cn-shanghai",
            **(account or {}),
        }
    )
    _account._dotenv = dict(dotenv or {})
    return BootstrapContext(_platform, _account)
