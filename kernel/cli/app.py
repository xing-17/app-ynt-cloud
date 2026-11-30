from __future__ import annotations

import argparse
from typing import Sequence

from kernel.bootstrap import BootstrapError
from kernel.domain import DomainObjectError, NotFoundError
from kernel.workspace import Workspace

from . import acc, bootstrap, deploy, mod, plt, preview, status
from ._common import error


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
    _parser.add_argument(
        "--root",
        default=None,
        help="app root holding `workspace/`; the app directory when not set",
    )
    _commands = _parser.add_subparsers(title="commands", metavar="<command>")
    plt.register(_commands)
    acc.register(_commands)
    mod.register(_commands)
    bootstrap.register(_commands)
    status.register(_commands)
    preview.register(_commands)
    deploy.register(_commands)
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
    _args: argparse.Namespace = _parser.parse_args(argv)
    _handler = getattr(_args, "handler", None)
    if _handler is None:
        _parser.print_help()
        return 0

    try:
        _workspace: Workspace = Workspace(_args.root)
        return _handler(_workspace, _args)
    except NotFoundError as e:
        error(e.args[0])
    except (BootstrapError, DomainObjectError, OSError) as e:
        error(str(e))
    return 1
