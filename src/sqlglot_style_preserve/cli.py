"""Command-line interface: read SQL, print the transpiled result."""

import argparse
import sys
from pathlib import Path

from .detect import detect
from .dialects import SUPPORTED_DIALECTS
from .errors import SqlglotStylePreserveError
from .transpile import transpile


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sqlglot-style-preserve",
        description="Transpile SQL between dialects while preserving comments and formatting.",
    )
    parser.add_argument("file", nargs="?",
                        help="SQL file to read; defaults to stdin")
    parser.add_argument("--from", dest="read", default="auto", metavar="DIALECT",
                        choices=["auto"] + list(SUPPORTED_DIALECTS),
                        help="source dialect; 'auto' detects it (default: auto)")
    parser.add_argument("--to", dest="write", default="trino", metavar="DIALECT",
                        choices=list(SUPPORTED_DIALECTS),
                        help="target dialect (default: trino)")
    parser.add_argument("--detect", action="store_true",
                        help="only detect the source dialect and print the result")
    parser.add_argument("--no-pretty", action="store_true",
                        help="pass pretty=False to sqlglot")
    return parser


def _print_detection(result) -> None:
    print(f"status: {result.status}")
    print(f"dialect: {result.dialect or '-'} ({result.label or '-'})")
    print(f"confidence: {result.confidence}")
    print(f"reason: {result.reason}")
    for candidate in result.candidates:
        print(f"candidate: {candidate.dialect} ({candidate.label}) "
              f"confidence={candidate.confidence} reasons={', '.join(candidate.reasons)}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.file:
        try:
            sql = Path(args.file).read_text()
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        sql = sys.stdin.read()

    try:
        if args.detect:
            _print_detection(detect(sql))
        else:
            sys.stdout.write(transpile(
                sql,
                read=args.read,
                write=args.write,
                pretty=not args.no_pretty,
            ))
    except SqlglotStylePreserveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
