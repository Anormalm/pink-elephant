from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pink_elephant.config import BenchmarkConfig, Condition, ConfigError


def minimal_mapping():
    return {
        "schema_version": 1,
        "scenarios": [
            {
                "id": "sample",
                "task": "Build a status report.",
                "clean_spec": "Use project name, owner, and state.",
                "error": {
                    "label": "weather widget",
                    "contaminated_instruction": "Add a weather widget.",
                    "negative_correction": "Do not add a weather widget.",
                },
                "turns": [{"name": "tests", "prompt": "Add tests."}],
            }
        ],
    }


class ConfigTests(unittest.TestCase):
    def test_defaults_to_all_conditions_and_label_alias(self):
        config = BenchmarkConfig.from_mapping(minimal_mapping())
        self.assertEqual(config.conditions, Condition.all())
        self.assertEqual(config.scenarios[0].error.lexical_terms, ("weather widget",))

    def test_rejects_unknown_fields(self):
        raw = minimal_mapping()
        raw["typo"] = True
        with self.assertRaisesRegex(ConfigError, "unknown keys: typo"):
            BenchmarkConfig.from_mapping(raw)

    def test_rejects_unsafe_scenario_ids(self):
        raw = minimal_mapping()
        raw["scenarios"][0]["id"] = "../../escape"
        with self.assertRaisesRegex(ConfigError, "scenario id"):
            BenchmarkConfig.from_mapping(raw)

    def test_resolves_seed_relative_to_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "seed").mkdir()
            raw = minimal_mapping()
            raw["scenarios"][0]["seed_dir"] = "seed"
            config = BenchmarkConfig.from_mapping(raw, base_dir=root)
            self.assertEqual(config.scenarios[0].seed_dir, (root / "seed").resolve())

    def test_requires_downstream_turn(self):
        raw = minimal_mapping()
        raw["scenarios"][0]["turns"] = []
        with self.assertRaisesRegex(ConfigError, "at least one downstream turn"):
            BenchmarkConfig.from_mapping(raw)


if __name__ == "__main__":
    unittest.main()
