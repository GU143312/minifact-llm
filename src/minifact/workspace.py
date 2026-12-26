"""Rebuild the published workspace without touching the checkout or requiring Git."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def _relative(name: str) -> Path:
    """Manifest names must be portable, unambiguous paths under a single root."""
    posix = PurePosixPath(name)
    if (not posix.parts or posix.is_absolute() or posix.as_posix() != name
            or ".." in posix.parts or "\\" in name or ":" in name
            or any(part.lower() == ".git" for part in posix.parts)):
        raise ValueError(f"Invalid replay path: {name!r}")
    return Path(*posix.parts)


def inventory(root: Path = ROOT):
    """Map the allowlisted release paths to current sources, including folder moves."""
    root = root.resolve()
    config = root / "configs"
    moves = json.loads((config / "replay.json").read_text("utf-8"))["moves"]
    lines = (config / "replay.sha256").read_text("utf-8").splitlines()
    if not lines:
        raise ValueError("Missing release inventory")
    used, sources, outputs = set(), set(), set()
    for line in lines:
        digest, sep, name = line.partition("  ")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid checksum for {name!r}")
        old = _relative(name)
        key = name if name in moves else old.parts[0]
        current = old
        if key in moves:
            current = _relative(moves[key]) / old.relative_to(_relative(key))
            used.add(key)
        src = root / current
        if src.resolve(strict=True) != src or not src.is_file():
            raise ValueError(f"Expected a regular release file: {current}")
        if current.as_posix().casefold() in sources or name.casefold() in outputs:
            raise ValueError(f"Duplicate source or destination: {name}")
        sources.add(current.as_posix().casefold())
        outputs.add(name.casefold())
        yield old, src, digest
    if moves.keys() != used:
        raise ValueError(f"Unused moves: {sorted(moves.keys() - used)}")


def _checked_bytes(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Published SHA-256 mismatch: {path}")
    return data


def check(root: Path = ROOT) -> int:
    """Validate the reorganized checkout, including the frozen code itself."""
    count = 0
    for _, path, digest in inventory(root):
        _checked_bytes(path, digest)
        count += 1
    return count


def prepare(destination: Path, root: Path = ROOT) -> int:
    """Publish an independent copy only after all paths and bytes have checked out."""
    dest = destination.absolute()
    if os.path.lexists(dest):
        raise FileExistsError(f"Choose a new directory, refusing to replace {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".replay-"))
    count = 0
    try:
        for old, src, digest in inventory(root):
            data = _checked_bytes(src, digest)
            target = staging / old
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
            count += 1
        if os.path.lexists(dest):
            raise FileExistsError(dest)
        staging.rename(dest)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return count
