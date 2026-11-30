from __future__ import annotations

import argparse
from typing import Sequence


def build_parser(
    prog: str | None = None,
) -> argparse.ArgumentParser:
    """
    Parser of the command line; commands are added as subparsers here.

    Args:
    ----------
        prog (str | None):
            Name shown in help; the name the program was invoked as when None,
            so an alias in `[project.scripts]` names itself

    """
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog=prog,
        description="Command line of the cloud platform.",
    )
    _parser.add_subparsers(title="commands", metavar="<command>")
    return _parser


def main(
    argv: Sequence[str] | None = None,
    prog: str | None = None,
) -> int:
    """
    Entry of the command line, for `[project.scripts]` and `python -m kernel.cli`.

    Args:
    ----------
        argv (Sequence[str] | None):
            Arguments without the program name; `sys.argv[1:]` when None
        prog (str | None):
            See `build_parser`

    """
    _parser: argparse.ArgumentParser = build_parser(prog)
    _parser.parse_args(argv)
    _parser.print_help()
    return 0
