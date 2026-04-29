"""Command-line interface for the Nilpotent Notions identity generator."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .build import build_assets, variant_names
from .config import DEFAULT_OUTPUT_DIR


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nilnot-logo",
        description="Generate Nilpotent Notions logo and splash assets.",
    )
    subparsers = parser.add_subparsers(dest="command")

    build = subparsers.add_parser("build", help="generate identity assets")
    build.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"directory for generated assets; default: {DEFAULT_OUTPUT_DIR}",
    )
    build.add_argument(
        "--variant",
        action="append",
        choices=variant_names(),
        help="asset variant to build; may be repeated; default builds all variants",
    )
    build.add_argument(
        "--all",
        action="store_true",
        help="explicitly build all asset variants",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        args = parser.parse_args(["build"] if argv is None else [*argv, "build"])

    if args.command == "build":
        variants = None if args.all or args.variant is None else tuple(args.variant)
        written = build_assets(args.output_dir, variants=variants)
        for path in written:
            print(path)
        return 0

    parser.error(f"unsupported command: {args.command}")
    return 2
