"""Command line interface.

Exit codes: 0 = everything matches, 1 = differences found, 2 = usage or I/O error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .compare import Report, compare_manifests, verify
from .hashing import DEFAULT_ALGORITHM
from .manifest import Manifest, build_manifest


def _print_report(report: Report) -> None:
    for label, items in (
        ("MISSING", report.missing),
        ("EXTRA", report.extra),
        ("MODIFIED", report.modified),
    ):
        for rel in items:
            print(f"{label}  {rel}")
    print(report.summary())


def _load_side(value: str, algorithm: str) -> Manifest:
    path = Path(value)
    if path.is_dir():
        return build_manifest(path, algorithm)
    return Manifest.load(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vaultcheck", description="Backup integrity verifier.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_manifest = sub.add_parser("manifest", help="build a manifest for a directory")
    p_manifest.add_argument("root", type=Path)
    p_manifest.add_argument("-o", "--output", type=Path, required=True)
    p_manifest.add_argument("--algorithm", default=DEFAULT_ALGORITHM)
    p_manifest.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    p_manifest.add_argument("--previous", type=Path, help="reuse digests from an older manifest")

    p_verify = sub.add_parser("verify", help="verify a directory against a manifest")
    p_verify.add_argument("root", type=Path)
    p_verify.add_argument("manifest", type=Path)
    p_verify.add_argument("--exclude", action="append", default=[], metavar="PATTERN")

    p_compare = sub.add_parser("compare", help="compare two directories or manifests")
    p_compare.add_argument("expected")
    p_compare.add_argument("actual")
    p_compare.add_argument("--algorithm", default=DEFAULT_ALGORITHM)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "manifest":
            previous = Manifest.load(args.previous) if args.previous else None
            manifest = build_manifest(args.root, args.algorithm, args.exclude, previous)
            manifest.save(args.output)
            print(f"Wrote {len(manifest.entries)} entries to {args.output}")
            return 0
        if args.command == "verify":
            report = verify(args.root, Manifest.load(args.manifest), args.exclude)
        else:
            report = compare_manifests(
                _load_side(args.expected, args.algorithm),
                _load_side(args.actual, args.algorithm),
            )
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _print_report(report)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
