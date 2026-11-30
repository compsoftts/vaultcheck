"""Comparison and verification logic."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .manifest import Manifest, build_manifest


@dataclass
class Report:
    """Differences between an expected state and an actual one."""

    missing: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    checked: int = 0

    @property
    def ok(self) -> bool:
        return not (self.missing or self.extra or self.modified)

    def summary(self) -> str:
        return (
            f"checked={self.checked} missing={len(self.missing)} "
            f"extra={len(self.extra)} modified={len(self.modified)}"
        )


def compare_manifests(expected: Manifest, actual: Manifest) -> Report:
    """Compare two manifests. Both must use the same hash algorithm."""
    if expected.algorithm != actual.algorithm:
        raise ValueError(f"Algorithm mismatch: {expected.algorithm} vs {actual.algorithm}")
    exp, act = expected.entries, actual.entries
    report = Report(checked=len(exp))
    report.missing = sorted(set(exp) - set(act))
    report.extra = sorted(set(act) - set(exp))
    report.modified = sorted(
        rel for rel in set(exp) & set(act) if exp[rel].digest != act[rel].digest
    )
    return report


def verify(root: Path, manifest: Manifest, exclude: Iterable[str] = ()) -> Report:
    """Hash ``root`` from scratch and compare it with ``manifest``."""
    actual = build_manifest(root, manifest.algorithm, exclude)
    return compare_manifests(manifest, actual)
