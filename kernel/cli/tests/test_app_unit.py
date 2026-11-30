from __future__ import annotations

import json

import pytest

from kernel.cli import build_parser, main
from kernel.workspace import Workspace


class TestHelp:
    def test_help_exits_cleanly(self, capsys):
        with pytest.raises(SystemExit) as _exit:
            main(["--help"])
        assert _exit.value.code == 0
        assert "usage:" in capsys.readouterr().out

    def test_prog_is_the_given_name(self, capsys):
        with pytest.raises(SystemExit):
            main(["--help"], prog="ynt")
        assert "usage: ynt" in capsys.readouterr().out

    def test_without_arguments_prints_help(self, capsys):
        assert main([], prog="ynt") == 0
        assert "usage: ynt" in capsys.readouterr().out


class TestParser:
    def test_unknown_command_exits_with_error(self):
        with pytest.raises(SystemExit) as _exit:
            build_parser("ynt").parse_args(["nope"])
        assert _exit.value.code == 2


@pytest.fixture
def root(tmp_path):
    _ws = tmp_path / "workspace"
    (_ws / "platforms").mkdir(parents=True)
    (_ws / "accounts").mkdir()
    (_ws / "modules" / "net").mkdir(parents=True)
    (_ws / "modules" / "app").mkdir()
    (_ws / "platforms" / "p.yml").write_text(
        "platform:\n  code: dev\n  name: dev-plt\n  alias: 开发\n", encoding="utf-8"
    )
    (_ws / "accounts" / "a.yml").write_text(
        "account:\n  code: prod\n  provider: alicloud\n  account: '123'\n  region: cn-shanghai\n"
        "  resources:\n    vpc:\n      main: {}\n",
        encoding="utf-8",
    )
    (_ws / "modules" / "net" / "module.yml").write_text("module:\n  code: net\n", encoding="utf-8")
    (_ws / "modules" / "app" / "module.yml").write_text(
        "module:\n  code: app\n  depends_on: [net]\n", encoding="utf-8"
    )
    return str(tmp_path)


class TestCommands:
    def test_bare_group_lists(self, root, capsys):
        assert main(["--root", root, "plt"], prog="ynt") == 0
        _out = capsys.readouterr().out
        assert "dev-plt" in _out
        assert "1 platform(s)" in _out

    def test_acc_list(self, root, capsys):
        assert main(["--root", root, "acc", "list"], prog="ynt") == 0
        _out = capsys.readouterr().out
        assert "alicloud" in _out
        assert "cn-shanghai" in _out

    def test_mod_list_shows_dependencies(self, root, capsys):
        assert main(["--root", root, "mod"], prog="ynt") == 0
        _lines = capsys.readouterr().out.splitlines()
        assert any(_l.startswith("app") and "net" in _l for _l in _lines)

    def test_plt_show_marks_inherited(self, root, capsys):
        assert main(["--root", root, "plt", "show", "dev"], prog="ynt") == 0
        assert "(inherited from the account)" in capsys.readouterr().out

    def test_acc_show_summarises_resources(self, root, capsys):
        assert main(["--root", root, "acc", "show", "prod"], prog="ynt") == 0
        assert "vpc: main" in capsys.readouterr().out

    def test_mod_show_transitive_dependencies(self, root, capsys):
        assert main(["--root", root, "mod", "show", "app"], prog="ynt") == 0
        assert "depends on   net" in capsys.readouterr().out

    def test_show_unknown_code_fails(self, root, capsys):
        assert main(["--root", root, "mod", "show", "nope"], prog="ynt") == 1
        assert "Module not found: 'nope'" in capsys.readouterr().err

    def test_invalid_root_fails(self, tmp_path, capsys):
        assert main(["--root", str(tmp_path / "missing"), "plt"], prog="ynt") == 1
        assert "error:" in capsys.readouterr().err


class _Calls(list):
    def __init__(self):
        super().__init__()
        self.stacks: list[str] = ["dev-prod-net-stack"]
        self.init_code: int = 0

    def of(self, name: str) -> list:
        return [_c for _c in self if _c[0][1] == name or _c[0][1:3] == name.split()]

    @property
    def preview(self):
        return self.of("preview")[0]


class TestPreview:
    @pytest.fixture
    def calls(self, root, monkeypatch):
        from pathlib import Path

        from kernel.cli import preview

        (Path(root) / "workspace" / "accounts" / "a.env").write_text(
            "ALICLOUD_ACCESS_KEY=ak\nALICLOUD_SECRET_KEY=sk\n", encoding="utf-8"
        )
        _calls = _Calls()

        class _Done:
            def __init__(self, returncode=0, stdout=""):
                self.returncode = returncode
                self.stdout = stdout
                self.stderr = ""

        def _run(command, env, **kwargs):
            _calls.append((command, env))
            if command[1:3] == ["stack", "ls"]:
                return _Done(stdout=json.dumps([{"name": _n} for _n in _calls.stacks]))
            if command[1:3] == ["stack", "init"]:
                return _Done(returncode=_calls.init_code)
            return _Done(returncode=3)

        monkeypatch.setattr(preview.shutil, "which", lambda _name: "/bin/pulumi")
        monkeypatch.setattr(preview.subprocess, "run", _run)
        return _calls

    def test_plt_and_acc_are_required_without_defaults(self, root, capsys, monkeypatch):
        monkeypatch.setattr(Workspace, "default_platform", None)
        monkeypatch.setattr(Workspace, "default_account", None)
        assert main(["--root", root, "preview", "net"], prog="ynt") == 1
        assert "--plt" in capsys.readouterr().err

    def test_defaults_fill_in_plt_and_acc(self, root, calls, monkeypatch):
        monkeypatch.setattr(Workspace, "default_platform", "dev")
        monkeypatch.setattr(Workspace, "default_account", "prod")
        main(["--root", root, "preview", "net"], prog="ynt")
        assert "dev-prod-net-stack" in calls.preview[0]

    def test_runs_pulumi_preview_on_the_derived_stack(self, root, calls, capsys):
        _code = main(
            ["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt"
        )
        _command, _env = calls.preview
        assert _code == 3
        assert _command[:4] == ["/bin/pulumi", "preview", "--stack", "dev-prod-net-stack"]
        assert _command[-1].endswith("workspace/modules/net")
        assert "stack=dev-prod-net-stack" in capsys.readouterr().out

    def test_backend_is_given_by_environment_only(self, root, calls):
        main(["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt")
        _env = calls.preview[1]
        assert _env["PULUMI_BACKEND_URL"].startswith("s3://dev-prod-pulumi-state?")
        assert _env["AWS_ACCESS_KEY_ID"] == "ak"
        assert _env["AWS_SECRET_ACCESS_KEY"] == "sk"

    def test_module_defaults_to_current_directory(self, root, calls, monkeypatch):
        from pathlib import Path

        monkeypatch.chdir(Path(root) / "workspace" / "modules" / "net")
        main(["--root", root, "preview", "--plt", "dev", "--acc", "prod"], prog="ynt")
        assert calls.preview[0][3] == "dev-prod-net-stack"

    def test_existing_stack_is_not_created_again(self, root, calls):
        main(["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt")
        assert calls.of("stack init") == []

    def test_missing_stack_is_created_without_selecting_it(self, root, calls):
        calls.stacks = []
        _code = main(
            ["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt"
        )
        _init = calls.of("stack init")[0][0]
        assert _init[3:5] == ["dev-prod-net-stack", "--no-select"]
        assert [_c[0][1] for _c in calls] == ["stack", "stack", "preview"]
        assert _code == 3

    def test_failed_stack_creation_stops_before_preview(self, root, calls):
        calls.stacks = []
        calls.init_code = 4
        _code = main(
            ["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt"
        )
        assert _code == 4
        assert calls.of("preview") == []

    def test_no_module_outside_a_module_directory_fails(self, root, calls, monkeypatch, capsys):
        monkeypatch.chdir(root)
        assert main(["--root", root, "preview", "--plt", "dev", "--acc", "prod"], prog="ynt") == 1
        assert "No module given" in capsys.readouterr().err
        assert calls == []

    def test_unknown_account_fails_before_running(self, root, calls, capsys):
        assert (
            main(["--root", root, "preview", "net", "--plt", "dev", "--acc", "x"], prog="ynt") == 1
        )
        assert "Account not found: 'x'" in capsys.readouterr().err
        assert calls == []

    def test_missing_credentials_fail_before_running(self, root, calls, monkeypatch, capsys):
        from pathlib import Path

        (Path(root) / "workspace" / "accounts" / "a.env").unlink()
        monkeypatch.delenv("ALICLOUD_ACCESS_KEY", raising=False)
        monkeypatch.delenv("ALICLOUD_SECRET_KEY", raising=False)
        assert (
            main(["--root", root, "preview", "net", "--plt", "dev", "--acc", "prod"], prog="ynt")
            == 1
        )
        assert "ALICLOUD_ACCESS_KEY" in capsys.readouterr().err
        assert calls == []


class TestBootstrapCommand:
    @pytest.fixture
    def contexts(self, monkeypatch):
        from kernel.bootstrap import BootstrapResult
        from kernel.cli import bootstrap

        _seen: list = []

        class _Fake:
            def __init__(self, created):
                self.created = created

            def ensure_state_backend(self):
                return BootstrapResult(state_bucket="b", backend_url="s3://b", created=self.created)

        def _for_context(context):
            _seen.append(context)
            return _Fake(created=len(_seen) == 1)

        monkeypatch.setattr(bootstrap.Bootstrap, "for_context", staticmethod(_for_context))
        return _seen

    def test_plt_is_required_without_default(self, root, capsys, monkeypatch):
        monkeypatch.setattr(Workspace, "default_platform", None)
        assert main(["--root", root, "bootstrap", "--acc", "prod"], prog="ynt") == 1
        assert "--plt" in capsys.readouterr().err

    def test_defaults_fill_in_plt_and_acc(self, root, contexts, monkeypatch):
        monkeypatch.setattr(Workspace, "default_platform", "dev")
        monkeypatch.setattr(Workspace, "default_account", "prod")
        assert main(["--root", root, "bootstrap"], prog="ynt") == 0
        assert (contexts[0].platform.code, contexts[0].account.code) == ("dev", "prod")

    def test_bootstraps_the_given_platform_and_account(self, root, contexts, capsys):
        assert main(["--root", root, "bootstrap", "--plt", "dev", "--acc", "prod"], prog="ynt") == 0
        assert contexts[0].state_bucket == "dev-prod-pulumi-state"
        assert "state bucket created" in capsys.readouterr().out

    def test_repeated_run_reports_existing_bucket(self, root, contexts, capsys):
        _argv = ["--root", root, "bootstrap", "--plt", "dev", "--acc", "prod"]
        main(_argv, prog="ynt")
        capsys.readouterr()
        assert main(_argv, prog="ynt") == 0
        assert "already exists" in capsys.readouterr().out

    def test_unknown_account_fails_before_bootstrapping(self, root, contexts, capsys):
        assert main(["--root", root, "bootstrap", "--plt", "dev", "--acc", "x"], prog="ynt") == 1
        assert "Account not found: 'x'" in capsys.readouterr().err
        assert contexts == []
