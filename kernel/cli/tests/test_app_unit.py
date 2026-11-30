from __future__ import annotations

import pytest

from kernel.cli import build_parser, main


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
