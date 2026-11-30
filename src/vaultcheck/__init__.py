"""vaultcheck: backup integrity verification."""

from .compare import Report, compare_manifests, verify
from .manifest import Entry, Manifest, build_manifest

__all__ = ["Entry", "Manifest", "Report", "build_manifest", "compare_manifests", "verify"]
__version__ = "0.1.0"
