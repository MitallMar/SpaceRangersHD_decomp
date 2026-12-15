#!/usr/bin/env python3
"""Hash a directory tree and compare two trees (original vs working copy).

Usage:
  python hash_tree.py SRC_DIR COPY_DIR OUT_PREFIX

Writes:
  <OUT_PREFIX>.sha256     relative-path, size, sha256 lines for COPY_DIR
  <OUT_PREFIX>.compare.json  comparison result for SRC_DIR vs COPY_DIR
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def sha256_file(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def scan(root: Path) -> dict[str, tuple[int, str]]:
    files = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            files.append((rel, p))
    out: dict[str, tuple[int, str]] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        hashes = list(ex.map(lambda item: sha256_file(item[1]), files))
    for (rel, p), digest in zip(files, hashes):
        out[rel] = (p.stat().st_size, digest)
    return out


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    src = Path(sys.argv[1])
    copy = Path(sys.argv[2])
    out_prefix = Path(sys.argv[3])
    print(f"scanning original: {src}", flush=True)
    a = scan(src)
    print(f"scanning copy:     {copy}", flush=True)
    b = scan(copy)

    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    diff = sorted(k for k in (set(a) & set(b)) if a[k] != b[k])

    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    with out_prefix.with_suffix(out_prefix.suffix + ".sha256").open("w", encoding="utf-8", newline="\n") as f:
        for rel in sorted(b):
            size, digest = b[rel]
            f.write(f"{digest}  {size:>12}  {rel}\n")

    result = {
        "source": str(src),
        "copy": str(copy),
        "source_files": len(a),
        "copy_files": len(b),
        "source_bytes": sum(v[0] for v in a.values()),
        "copy_bytes": sum(v[0] for v in b.values()),
        "only_in_source": only_a,
        "only_in_copy": only_b,
        "different_files": diff,
        "identical": not (only_a or only_b or diff),
    }
    out_prefix.with_suffix(out_prefix.suffix + ".compare.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: result[k] for k in ("source_files", "copy_files", "source_bytes", "copy_bytes", "identical")}, ensure_ascii=False))
    if not result["identical"]:
        print("MISMATCHES:", len(only_a), len(only_b), len(diff))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
