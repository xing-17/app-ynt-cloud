from __future__ import annotations

import argparse
import shlex
import sys

from kernel.domain import NotFoundError
from kernel.workspace.workspace import Workspace


def backend(
    platform_code: str,
    account_code: str,
) -> dict[str, str]:
    """Shell variables to create and use the Pulumi state bucket of one platform account."""
    _ws: Workspace = Workspace()
    _platform = _ws.get_platform(platform_code)
    _account = _ws.get_account(account_code)
    _env: dict[str, str] = _account.dotenv
    for _key in ("ALICLOUD_ACCESS_KEY", "ALICLOUD_SECRET_KEY"):
        if not _env.get(_key):
            raise KeyError(f"{_key} missing in {_account.dotenv_path}")
    _bucket: str = f"{_platform.code}-{_account.code}-pulumi-states"
    return {
        "BUCKET": _bucket,
        "REGION": _account.region,
        "ALICLOUD_ACCESS_KEY": _env["ALICLOUD_ACCESS_KEY"],
        "ALICLOUD_SECRET_KEY": _env["ALICLOUD_SECRET_KEY"],
        "BACKEND_URL": (
            f"s3://{_bucket}?endpoint=oss-{_account.region}.aliyuncs.com&region={_account.region}"
        ),
    }


def main() -> int:
    _parser = argparse.ArgumentParser(prog="kernel.workspace.cli")
    _parser.add_argument("command", choices=["backend"])
    _parser.add_argument("platform")
    _parser.add_argument("account")
    _args = _parser.parse_args()
    try:
        _vars: dict[str, str] = backend(_args.platform, _args.account)
    except (NotFoundError, KeyError) as e:
        # KeyError repr-quotes its message
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 1
    # Output is meant for `eval` in a shell
    for _k, _v in _vars.items():
        print(f"{_k}={shlex.quote(_v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
