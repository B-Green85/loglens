from __future__ import annotations

import argparse
import json
import sys

from loglens.analyzer import analyze_lines


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loglens",
        description="Group and summarize log errors.",
    )
    subparsers = parser.add_subparsers(dest="command")

    analyze = subparsers.add_parser(
        "analyze",
        help="Analyze a log file for recurring error patterns.",
    )
    analyze.add_argument(
        "logfile",
        help="Path to the log file to analyze.",
    )
    analyze.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of top signatures to display (default: 10).",
    )
    analyze.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output results as JSON.",
    )

    return parser


def run_analyze(args: argparse.Namespace) -> int:
    try:
        with open(args.logfile) as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Error: file not found: {args.logfile}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"Error: could not read file: {e}", file=sys.stderr)
        return 1

    signatures = analyze_lines(lines)
    top_signatures = signatures[: args.top]

    if args.json_output:
        output = [
            {
                "pattern": sig.pattern,
                "count": sig.count,
                "sample": sig.sample,
            }
            for sig in top_signatures
        ]
        print(json.dumps(output, indent=2))
    else:
        for i, sig in enumerate(top_signatures, 1):
            print(f"{i}. ({sig.count}x) {sig.pattern}")
            print(f"   sample: {sig.sample}")
            print()

    return 0


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        sys.exit(2)

    if args.command == "analyze":
        sys.exit(run_analyze(args))


if __name__ == "__main__":
    main()
