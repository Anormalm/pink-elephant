from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pink_elephant.workspace import (
    WorkspaceError,
    create_fresh_workspace,
    diff_snapshots,
    snapshot,
)


class WorkspaceTests(unittest.TestCase):
    def test_copies_seed_and_excludes_repository_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            seed = root / "seed"
            seed.mkdir()
            (seed / "app.py").write_text("x = 1\n", encoding="utf-8")
            (seed / ".git").mkdir()
            (seed / ".git" / "config").write_text("private", encoding="utf-8")
            destination = create_fresh_workspace(root / "workspace", seed)
            self.assertTrue((destination / "app.py").exists())
            self.assertFalse((destination / ".git").exists())

    def test_rejects_seed_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            seed = root / "seed"
            seed.mkdir()
            target = root / "outside.txt"
            target.write_text("outside", encoding="utf-8")
            (seed / "link.txt").symlink_to(target)
            with self.assertRaisesRegex(WorkspaceError, "symlink"):
                create_fresh_workspace(root / "workspace", seed)

    def test_refuses_to_reuse_nonempty_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "workspace"
            destination.mkdir()
            (destination / "old.txt").write_text("old", encoding="utf-8")
            with self.assertRaisesRegex(WorkspaceError, "non-empty"):
                create_fresh_workspace(destination)

    def test_snapshot_diff_reports_added_modified_deleted(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            old = workspace / "old.txt"
            changed = workspace / "changed.txt"
            old.write_text("old", encoding="utf-8")
            changed.write_text("before", encoding="utf-8")
            before = snapshot(workspace)
            old.unlink()
            changed.write_text("after", encoding="utf-8")
            (workspace / "new.txt").write_text("new", encoding="utf-8")
            changes = {
                item.path: item.change for item in diff_snapshots(before, snapshot(workspace))
            }
            self.assertEqual(
                changes,
                {"changed.txt": "modified", "new.txt": "added", "old.txt": "deleted"},
            )


if __name__ == "__main__":
    unittest.main()
