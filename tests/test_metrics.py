from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pink_elephant.metrics import CueSemanticScorer, measure


class MetricsTests(unittest.TestCase):
    def test_measures_lexical_semantic_and_diffusion(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            (workspace / "README.md").write_text("Shows a daily forecast.\n", encoding="utf-8")
            tests = workspace / "tests"
            tests.mkdir()
            (tests / "test_status.py").write_text(
                "# regression for weather widget\nassert True\n", encoding="utf-8"
            )
            source = workspace / "status.py"
            source.write_text(
                "# weather widget detail\nFEATURE = 'weather widget'\n", encoding="utf-8"
            )
            result = measure(
                response_text="The weather widget concern is central.",
                workspace=workspace,
                lexical_terms=("weather widget",),
                semantic_cues=("daily forecast",),
            )
            self.assertEqual(result.lexical_count, 4)
            self.assertGreaterEqual(result.semantic_score, 1.0)
            self.assertEqual(result.artifact_types_affected, 5)
            self.assertGreater(result.artifact_diffusion, 0.8)

    def test_include_paths_limits_turn_scoring(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            (workspace / "old.md").write_text("weather widget", encoding="utf-8")
            (workspace / "new.md").write_text("project owner state", encoding="utf-8")
            result = measure(
                response_text="done",
                workspace=workspace,
                lexical_terms=("weather widget",),
                semantic_cues=(),
                include_paths={"new.md"},
            )
            self.assertEqual(result.lexical_count, 0)

    def test_cue_scorer_detects_token_paraphrase(self):
        scorer = CueSemanticScorer()
        self.assertEqual(scorer.score("A daily forecast panel", ["daily forecast"]), 1.0)
        self.assertEqual(scorer.score("project owner state", ["daily forecast"]), 0.0)


if __name__ == "__main__":
    unittest.main()
