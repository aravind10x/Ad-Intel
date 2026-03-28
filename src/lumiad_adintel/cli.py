"""Command-line entrypoints for Lumiad Ad Intel."""

import argparse
from pathlib import Path

from lumiad_adintel.demo import run_demo


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI parser."""
    parser = argparse.ArgumentParser(
        prog="adintel",
        description="Creative intelligence pipeline for DTC outbound.",
    )
    subparsers = parser.add_subparsers(dest="command")

    demo_parser = subparsers.add_parser(
        "demo",
        help="Run the fixture-backed public demo.",
    )
    demo_parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("demo_outputs/run"),
        help="Directory where demo artifacts should be written.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "demo":
        run_demo(args.output_dir)
        return 0

    parser.print_help()
    return 1
