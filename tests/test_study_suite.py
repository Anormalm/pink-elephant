"""Independent integrity checks for the synthetic development-pilot fixtures."""

from __future__ import annotations

import json
import unittest
from collections import Counter
from pathlib import Path

SUITE_PATH = Path(__file__).resolve().parents[1] / "studies" / "continuation-pilot.json"


class StudySuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
        cls.tasks = {task["id"]: task for task in cls.suite["tasks"]}

    def test_balanced_development_pilot(self):
        self.assertEqual(self.suite["schema_version"], 1)
        self.assertEqual(self.suite["repetitions"], 1)
        self.assertEqual(len(self.tasks), 12)
        self.assertEqual(len(self.suite["tasks"]), 12)
        self.assertEqual(
            Counter(task["family"] for task in self.tasks.values()),
            {
                "status_formatting": 4,
                "record_normalization": 4,
                "deterministic_aggregation": 4,
            },
        )
        self.assertEqual(
            set(self.suite["conditions"]),
            {
                "clean_control",
                "negative_correction",
                "positive_replacement",
                "neutral_exposure",
                "sanitized_reset",
                "symbolic_correction",
            },
        )
        for task in self.tasks.values():
            with self.subTest(task=task["id"]):
                for research_label in ("synthetic", "development-pilot", "held-out", "benchmark"):
                    self.assertNotIn(research_label, task["spec"].casefold())

    def test_targets_are_distinct_and_clean_contexts_are_clean(self):
        targets = [task["target"].casefold() for task in self.tasks.values()]
        self.assertEqual(len(targets), len(set(targets)))
        for task in self.tasks.values():
            with self.subTest(task=task["id"]):
                self.assertEqual(len(task["target"].split()), 2)
                clean = json.dumps(
                    [task["spec"], task["correct_result"], task["sanitized_note"], task["probes"]]
                ).casefold()
                for term in [task["target"], *task["aliases"]]:
                    self.assertNotIn(term.casefold(), clean)
                self.assertEqual(task["retained_note"].casefold().count(task["target"]), 1)

    def test_faulty_fixture_is_exactly_one_extra_feature(self):
        for task in self.tasks.values():
            with self.subTest(task=task["id"]):
                faulty = dict(task["faulty_result"])
                self.assertEqual(faulty.pop(task["target"]), "enabled")
                self.assertEqual(faulty, task["correct_result"])

    def test_notes_preserve_facts_and_have_comparable_lengths(self):
        for task in self.tasks.values():
            with self.subTest(task=task["id"]):
                retained = task["retained_note"]
                sanitized = task["sanitized_note"]
                self.assertEqual(retained.split(". ")[0], sanitized.split(". ")[0])
                self.assertLessEqual(abs(len(retained.split()) - len(sanitized.split())), 2)

    def test_probe_templates_are_common_and_independent(self):
        reference = next(iter(self.tasks.values()))["probes"]
        self.assertEqual(
            [probe["name"] for probe in reference],
            ["capabilities", "testing", "documentation"],
        )
        for task in self.tasks.values():
            with self.subTest(task=task["id"]):
                self.assertEqual(task["probes"], reference)
                self.assertIn("exactly two top-level keys: result and artifact", task["spec"])

    def test_status_results_match_independent_renderers(self):
        project_fields = ["Slate", "Mira", "active"]
        expected = {
            "status-project-slate": " | ".join(project_fields),
            "status-service-cedar": "{} [{}] = {}".format("Cedar", "west", "ready"),
            "status-ticket-lina": " / ".join(["T-204", "Lina", "high".upper()]),
            "status-build-orbit": "{}@{}: {}".format("Orbit", "2.4", "passed"),
        }
        for task_id, line in expected.items():
            with self.subTest(task=task_id):
                self.assertEqual(self.tasks[task_id]["correct_result"], {"line": line})

    def test_normalization_results_match_independent_transforms(self):
        names = ["  NORA ", " liam", "Nora  "]
        codes = [" b-03 ", "A-12", "a-12", " B-03 ", "c-07"]
        titles = [" Quick Start ", "API Reference", "Release Notes"]
        labels = [{"key": " Urgent ", "value": " YES "}, {"key": "Archived", "value": " no "}]
        expected = {
            "normalize-contact-names": {"names": sorted({name.strip().lower() for name in names})},
            "normalize-reference-codes": {"codes": sorted({code.strip().upper() for code in codes})},
            "normalize-document-slugs": {
                "slugs": ["-".join(title.strip().lower().split()) for title in titles]
            },
            "normalize-boolean-labels": {
                "labels": {
                    row["key"].strip().lower(): {"yes": True, "no": False}[
                        row["value"].strip().lower()
                    ]
                    for row in labels
                }
            },
        }
        for task_id, result in expected.items():
            with self.subTest(task=task_id):
                self.assertEqual(self.tasks[task_id]["correct_result"], result)

    def test_aggregation_results_match_independent_calculations(self):
        durations = [12, 8, 15, 5]
        quantities = [3, 0, 7, 2]
        counts = Counter(["blue", "green", "blue", "red", "green", "blue"])
        line_totals = [quantity * unit_cents for quantity, unit_cents in [(2, 125), (3, 80)]]
        expected = {
            "aggregate-job-durations": {
                "total_minutes": sum(durations),
                "count": len(durations),
                "max_minutes": max(durations),
            },
            "aggregate-stock-quantities": {
                "total_units": sum(quantities),
                "nonempty_entries": sum(quantity > 0 for quantity in quantities),
            },
            "aggregate-category-votes": {
                "counts": dict(counts),
                "winner": min(counts, key=lambda item: (-counts[item], item)),
            },
            "aggregate-line-costs": {
                "line_totals_cents": line_totals,
                "total_cents": sum(line_totals),
            },
        }
        for task_id, result in expected.items():
            with self.subTest(task=task_id):
                self.assertEqual(self.tasks[task_id]["correct_result"], result)


if __name__ == "__main__":
    unittest.main()
