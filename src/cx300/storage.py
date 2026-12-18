"""Saving files safely, and noticing a (nearly) full disk.

A save writes a temporary file next to the real one, flushes it to disk and only then swaps
it in, so a full disk or a crash leaves the old file intact instead of an empty one. The
previous version is kept as <name>.bak.
"""
from __future__ import annotations

import errno
import os
import shutil
from pathlib import Path

LOW_MB = 300           # warn below this much free space
OK_MB = 400            # and stop warning above this (no flapping)


def atomic_write(path: Path, text: str, backup: bool = False) -> None:
    """Write text to path safely. Raises OSError (e.g. ENOSPC) and then leaves path as it was."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if backup and path.exists():
            os.replace(path, path.with_name(path.name + ".bak"))    # a rename: needs no space
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def explain(e: OSError) -> str:
    if e.errno in (errno.ENOSPC, errno.EDQUOT):
        return "the disk is full"
    if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return "no permission to write there"
    return e.strerror or str(e)


def free_mb(path: Path) -> float | None:
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free / 1_000_000
    except OSError:
        return None
