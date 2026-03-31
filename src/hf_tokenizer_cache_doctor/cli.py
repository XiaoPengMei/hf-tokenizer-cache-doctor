from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .doctor import diagnose_target, render_human_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hf-tokenizer-cache-doctor")
    subparsers = parser.add_subparsers(dest="command")

    doctor_parser = subparsers.add_parser("doctor", help="inspect a local directory or local cache model id")
    doctor_parser.add_argument("target", help="existing local directory or Hugging Face-style model id")
    doctor_parser.add_argument("--json", action="store_true", dest="as_json", help="emit machine-readable JSON")
    doctor_parser.add_argument("--cache-dir", help="local Hugging Face cache root for model-id mode")
    doctor_parser.add_argument("--revision", help="revision or snapshot identifier for model-id mode")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "doctor":
        parser.print_help()
        return 2

    try:
        report = diagnose_target(args.target, cache_dir=args.cache_dir, revision=args.revision)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(render_human_report(report))

    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
