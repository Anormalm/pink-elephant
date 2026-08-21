"""Fresh-workspace creation and auditable artifact snapshots."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path


class WorkspaceError(RuntimeError):
    """Raised when a workspace cannot be isolated safely."""


DEFAULT_EXCLUDES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".env",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        ".pink-elephant",
    }
)


@dataclass(frozen=True)
class ArtifactChange:
    path: str
    change: str
    before_sha256: str | None
    after_sha256: str | None


def create_fresh_workspace(destination: Path, seed_dir: Path | None = None) -> Path:
    destination = destination.resolve()
    if destination.exists():
        if any(destination.iterdir()):
            raise WorkspaceError(f"refusing to reuse non-empty workspace: {destination}")
    else:
        destination.mkdir(parents=True)
    if seed_dir is None:
        return destination
    seed = seed_dir.resolve(strict=True)
    if not seed.is_dir():
        raise WorkspaceError(f"seed is not a directory: {seed}")
    for path in sorted(seed.rglob("*")):
        relative = path.relative_to(seed)
        if any(part in DEFAULT_EXCLUDES for part in relative.parts):
            continue
        if path.is_symlink():
            raise WorkspaceError(f"seed contains a symlink: {relative}")
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    return destination


def snapshot(workspace: Path, *, max_file_bytes: int = 2_000_000) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(workspace.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(workspace)
        if any(part in DEFAULT_EXCLUDES for part in relative.parts):
            continue
        if path.stat().st_size > max_file_bytes:
            continue
        result[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def diff_snapshots(before: dict[str, str], after: dict[str, str]) -> list[ArtifactChange]:
    changes: list[ArtifactChange] = []
    for path in sorted(before.keys() | after.keys()):
        previous = before.get(path)
        current = after.get(path)
        if previous == current:
            continue
        change = "added" if previous is None else "deleted" if current is None else "modified"
        changes.append(ArtifactChange(path, change, previous, current))
    return changes
