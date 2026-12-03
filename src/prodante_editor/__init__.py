"""ProDante-Text Editor: a terminal code editor built with Textual."""

from __future__ import annotations

import argparse
from pathlib import Path

__version__ = "0.1.0"


def main(argv: list[str] | None = None) -> None:
    """Console entry point: ``prodante-editor [PATH]``."""
    parser = argparse.ArgumentParser(
        prog="prodante-editor",
        description="ProDante-Text Editor - a terminal code editor.",
    )
    parser.add_argument(
        "path", nargs="?", default=".",
        help="Folder to open, or a file to open (its folder becomes the workspace). Default: current folder.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    path = Path(args.path).expanduser().resolve()
    if path.is_file():
        root, initial_file = path.parent, path
    elif path.is_dir():
        root, initial_file = path, None
    else:
        parser.error(f"No such file or folder: {args.path}")

    from .app import ProDanteApp  # Imported late so --help/--version stay fast.

    ProDanteApp(root, initial_file=initial_file).run()
