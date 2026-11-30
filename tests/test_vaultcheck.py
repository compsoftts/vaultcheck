import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from vaultcheck import Manifest, build_manifest, compare_manifests, verify
from vaultcheck.cli import main
from vaultcheck.hashing import hash_file
from vaultcheck.manifest import iter_files


@pytest.fixture()
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "src_tree"
    root.mkdir()
    (root / "a.txt").write_text("alpha")
    (root / "sub").mkdir()
    (root / "sub" / "b.txt").write_text("beta")
    (root / "sub" / "skip.tmp").write_text("junk")
    return root


def test_hash_file_matches_hashlib(tmp_path: Path) -> None:
    f = tmp_path / "x"
    f.write_bytes(b"hello" * 1000)
    assert hash_file(f, chunk_size=7) == hashlib.sha256(b"hello" * 1000).hexdigest()


def test_hash_file_rejects_unknown_algorithm(tmp_path: Path) -> None:
    f = tmp_path / "x"
    f.write_text("x")
    with pytest.raises(ValueError):
        hash_file(f, "nope")


def test_iter_files_excludes_patterns(tree: Path) -> None:
    assert list(iter_files(tree, ["*.tmp"])) == ["a.txt", "sub/b.txt"]


def test_iter_files_skips_symlinks(tree: Path) -> None:
    try:
        os.symlink(tree / "a.txt", tree / "link.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unsupported")
    assert "link.txt" not in list(iter_files(tree))


def test_manifest_roundtrip(tree: Path, tmp_path: Path) -> None:
    m = build_manifest(tree, exclude=["*.tmp"])
    out = tmp_path / "m.json"
    m.save(out)
    assert Manifest.load(out) == m


def test_manifest_bad_version() -> None:
    with pytest.raises(ValueError):
        Manifest.from_json(json.dumps({"version": 99, "algorithm": "sha256", "files": {}}))


def test_build_manifest_requires_directory(tmp_path: Path) -> None:
    with pytest.raises(NotADirectoryError):
        build_manifest(tmp_path / "missing")


def test_verify_clean(tree: Path) -> None:
    assert verify(tree, build_manifest(tree)).ok


def test_verify_detects_all_difference_types(tree: Path) -> None:
    m = build_manifest(tree)
    (tree / "a.txt").write_text("ALPHA")
    (tree / "sub" / "b.txt").unlink()
    (tree / "new.txt").write_text("new")
    report = verify(tree, m)
    assert report.modified == ["a.txt"]
    assert report.missing == ["sub/b.txt"]
    assert report.extra == ["new.txt"]
    assert not report.ok
    assert "modified=1" in report.summary()


def test_incremental_reuses_unchanged_digests(tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = build_manifest(tree)
    calls: list[Any] = []
    import vaultcheck.manifest as mod

    real = mod.hash_file

    def spy(*args: Any, **kwargs: Any) -> str:
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(mod, "hash_file", spy)
    (tree / "a.txt").write_text("changed!")
    second = build_manifest(tree, previous=first)
    assert len(calls) == 1
    assert second.entries["sub/b.txt"] == first.entries["sub/b.txt"]


def test_compare_algorithm_mismatch(tree: Path) -> None:
    with pytest.raises(ValueError):
        compare_manifests(build_manifest(tree, "sha256"), build_manifest(tree, "md5"))


def test_cli_manifest_verify(tree: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "m.json"
    assert main(["manifest", str(tree), "-o", str(out), "--exclude", "*.tmp"]) == 0
    assert main(["verify", str(tree), str(out), "--exclude", "*.tmp"]) == 0
    (tree / "a.txt").write_text("tampered")
    assert main(["verify", str(tree), str(out), "--exclude", "*.tmp"]) == 1
    assert "MODIFIED  a.txt" in capsys.readouterr().out


def test_cli_compare_two_directories(tree: Path, tmp_path: Path) -> None:
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "a.txt").write_text("alpha")
    assert main(["compare", str(tree), str(copy)]) == 1


def test_cli_incremental_flag(tree: Path, tmp_path: Path) -> None:
    out = tmp_path / "m.json"
    assert main(["manifest", str(tree), "-o", str(out)]) == 0
    assert main(["manifest", str(tree), "-o", str(out), "--previous", str(out)]) == 0


def test_cli_error_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["verify", str(tmp_path / "nope"), str(tmp_path / "nope.json")])
    assert code == 2
    assert "error:" in capsys.readouterr().err
