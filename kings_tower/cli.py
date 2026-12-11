"""Command line for Kings Tower. Opens a native window. Never places a trade."""

from __future__ import annotations

import argparse
import os
import sys

from kings_tower.desk import build_state, format_check
from kings_tower.paths import resolve_home


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kings-tower",
        description="Kings Tower command center. Read only. It never places a trade.",
    )
    parser.add_argument("--demo", action="store_true", help="Use the saved sample record. No credentials.")
    parser.add_argument("--kings-call-home", metavar="FOLDER", help="Folder that contains kings_call, .env, and the notebook.")
    parser.add_argument("--check", action="store_true", help="Print a short status and exit. No window.")
    parser.add_argument("--size", default="1366x768", help="Window size, widthxheight. Default 1366x768.")
    parser.add_argument("--shots", metavar="FOLDER", help=argparse.SUPPRESS)
    return parser


def parse_size(text: str) -> tuple[int, int]:
    try:
        width_s, height_s = text.lower().split("x", 1)
        width, height = int(width_s), int(height_s)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Size should look like 1366x768.") from exc
    if width < 320 or height < 480:
        raise argparse.ArgumentTypeError("Size should be at least 320x480.")
    return width, height


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    demo = bool(args.demo or os.environ.get("KINGS_TOWER_DEMO") == "1")
    home, source_kind = resolve_home(args.kings_call_home)
    if args.check:
        print(format_check(build_state(home, source_kind, demo)))
        return 0
    try:
        size = parse_size(args.size)
    except argparse.ArgumentTypeError as exc:
        print(exc, file=sys.stderr)
        return 2
    from kings_tower.window import run

    run(home, source_kind, demo, size, args.shots)
    return 0
