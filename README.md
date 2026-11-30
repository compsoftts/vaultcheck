# vaultcheck

[![CI](https://github.com/compsoftts/vaultcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/compsoftts/vaultcheck/actions)

Backup integrity verifier. Build a hash manifest of a folder, then verify any copy of it
(NAS, external drive, cloud mirror) against that manifest to catch missing files, unexpected
files and silent corruption (bit rot). Zero runtime dependencies, Python 3.9+.

## Install

```bash
pip install -e .
```

## Usage

```bash
# 1. Record what the source looks like
vaultcheck manifest /data/projects -o projects.json --exclude "*.tmp" --exclude ".cache"

# 2. Verify a backup copy against it
vaultcheck verify /mnt/nas/projects projects.json

# 3. Compare two copies directly (directories or manifests)
vaultcheck compare /mnt/nas/projects /media/external/projects

# 4. Incremental manifest refresh (unchanged size+mtime files are not re-read)
vaultcheck manifest /data/projects -o projects.json --previous projects.json
```

Exit codes: `0` everything matches, `1` differences found, `2` usage or I/O error. That makes it
easy to use from cron or CI.

Sample output:

```
MODIFIED  reports/2026-q3.xlsx
MISSING   photos/img_0042.jpg
EXTRA     scratch/notes.txt
checked=1834 missing=1 extra=1 modified=1
```

## Library

```python
from pathlib import Path
from vaultcheck import build_manifest, verify

manifest = build_manifest(Path("/data/projects"), exclude=["*.tmp"])
report = verify(Path("/mnt/nas/projects"), manifest)
if not report.ok:
    print(report.summary())
```

## Design notes

- **Verification always rehashes.** Incremental mode is only for *building* manifests; if it
  trusted size and mtime during verification it would miss bit rot, which is the point of the tool.
- Paths are stored POSIX-style and relative, so manifests are portable across operating systems.
- Symlinks are skipped, and hashing is chunked so large files do not load into memory.

## Development

```bash
pip install -e ".[dev]"
ruff check . && mypy src && pytest --cov=vaultcheck
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md). Licensed under MIT.
