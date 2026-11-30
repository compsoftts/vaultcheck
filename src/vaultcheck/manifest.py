"""Manifest model, building and persistence."""

from __future__ import annotations

import fnmatch
import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .hashing import DEFAULT_ALGORITHM, hash_file

MANIFEST_VERSION = 1


@dataclass(frozen=True)
class Entry:
    """One file in a manifest."""

    digest: str
    size: int
    mtime_ns: int


@dataclass
class Manifest:
    """A mapping of POSIX-style relative paths to :class:`Entry` records."""

    algorithm: str = DEFAULT_ALGORITHM
    entries: dict[str, Entry] = field(default_factory=dict)

    def to_json(self) -> str:
        payload = {
            "version": MANIFEST_VERSION,
            "algorithm": self.algorithm,
            "files": {
                rel: {"digest": e.digest, "size": e.size, "mtime_ns": e.mtime_ns}
                for rel, e in sorted(self.entries.items())
            },
        }
        return json.dumps(payload, indent=2)

    @classmethod
    def from_json(cls, text: str) -> Manifest:
        data = json.loads(text)
        if data.get("version") != MANIFEST_VERSION:
            raise ValueError(f"Unsupported manifest version: {data.get('version')!r}")
        entries = {
            rel: Entry(info["digest"], int(info["size"]), int(info["mtime_ns"]))
            for rel, info in data["files"].items()
        }
        return cls(algorithm=data["algorithm"], entries=entries)

    def save(self, path: Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Manifest:
        return cls.from_json(Path(path).read_text(encoding="utf-8"))


def _excluded(rel: str, patterns: Iterable[str]) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in patterns)


def iter_files(root: Path, exclude: Iterable[str] = ()) -> Iterator[str]:
    """Yield relative POSIX paths of regular files under ``root``, in sorted order."""
    patterns = list(exclude)
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            if full.is_symlink() or not full.is_file():
                continue
            rel = full.relative_to(root).as_posix()
            if not _excluded(rel, patterns):
                yield rel


def build_manifest(
    root: Path,
    algorithm: str = DEFAULT_ALGORITHM,
    exclude: Iterable[str] = (),
    previous: Manifest | None = None,
) -> Manifest:
    """Hash every file under ``root``.

    When ``previous`` is given (and used the same algorithm), files whose size and
    modification time are unchanged reuse the old digest instead of being re-read.
    Use a full rebuild (no ``previous``) when you want to detect silent corruption.
    """
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    reuse = previous.entries if previous and previous.algorithm == algorithm else {}
    manifest = Manifest(algorithm=algorithm)
    for rel in iter_files(root, exclude):
        full = root / rel
        stat = full.stat()
        old = reuse.get(rel)
        if old and old.size == stat.st_size and old.mtime_ns == stat.st_mtime_ns:
            manifest.entries[rel] = old
            continue
        manifest.entries[rel] = Entry(hash_file(full, algorithm), stat.st_size, stat.st_mtime_ns)
    return manifest
