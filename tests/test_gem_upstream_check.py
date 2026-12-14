import tempfile
import unittest
from pathlib import Path

from scripts.gem_upstream_check import focal_panels, upstream


class UpstreamCheckTest(unittest.TestCase):
    def test_reject_changed_upstream_before_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tasks/math").mkdir(parents=True)
            (root / "tasks/math/task_math.py").write_text("not the pinned evaluator")
            with self.assertRaisesRegex(ValueError, "unexpected upstream"):
                upstream(root)

    def test_panel_size(self):
        self.assertEqual([(tag, len(p)) for tag, p in focal_panels()],
                         [("openai", 96), ("deepseek", 96), ("astra", 96)])
