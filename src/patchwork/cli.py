"""Command-line interface for Patchwork."""

import argparse

from patchwork import __version__


def _add_m1(subparsers: argparse._SubParsersAction) -> None:
    m1 = subparsers.add_parser("m1", help="Module 1: code graph construction")
    m1_sub = m1.add_subparsers(dest="m1_command", required=True)
    m1_sub.add_parser("build", help="Build the code graph (not implemented)")
    m1_sub.add_parser("rank", help="Rank graph nodes (not implemented)")


def _add_m2(subparsers: argparse._SubParsersAction) -> None:
    m2 = subparsers.add_parser("m2", help="Module 2: retrieval (not implemented)")
    m2.add_subparsers(dest="m2_command", required=True).add_parser(
        "search", help="Search (not implemented)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="patchwork", description=__doc__)
    parser.add_argument("--version", action="version", version=f"patchwork {__version__}")
    subparsers = parser.add_subparsers(dest="module", required=True)
    _add_m1(subparsers)
    _add_m2(subparsers)
    return parser


def app(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.module == "m1":
        print(f"m1 {args.m1_command}: not implemented")
    elif args.module == "m2":
        print(f"m2 {args.m2_command}: not implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(app())
