from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pink_elephant.study import StudyConfig, StudyEchoAdapter, StudyRunner
from scripts.build_acl_report import model_report, render_tables, strip_boundary_fences


class ACLReportTests(unittest.TestCase):
    def test_boundary_sensitivity_does_not_repair_json_or_remove_prose(self):
        self.assertEqual(strip_boundary_fences('```json\n{"a": 1}```'), '{"a": 1}')
        self.assertEqual(strip_boundary_fences('{"a": 1}\n```'), '{"a": 1}')
        self.assertEqual(strip_boundary_fences('{"a": 1}\n}'), '{"a": 1}\n}')
        self.assertEqual(strip_boundary_fences('Here: ```json\n{"a": 1}\n```'), 'Here: ```json\n{"a": 1}')

    def test_software_execution_cannot_be_empirical_evidence(self):
        plan = json.loads(Path("studies/acl2027-plan.json").read_text())
        config = StudyConfig.load(plan["base_config"]).select(tasks=["status-project-slate"])
        with tempfile.TemporaryDirectory() as tmp:
            events = StudyRunner(config, StudyEchoAdapter(), output_dir=tmp, max_calls=18).run()
            plan["models"].append({"model": "offline-fixture-echo", "provider": None})
            with self.assertRaisesRegex(ValueError, "software tests"):
                model_report(events, plan)

    def test_partial_log_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_text(json.dumps({"event": "study_started"}) + "\n")
            with self.assertRaisesRegex(ValueError, "partial logs"):
                model_report(path, {})

    def test_tables_are_derived_from_supplied_counts_and_contrasts(self):
        reports = [{
            "model": model,
            "conditions": {"negative_correction": {"outcomes": {
                "lexical_any": {"positive": 7}, "lexical_repeated": {"positive": 3},
                "functional_failure": {"positive": 2},
            }}},
            "contrasts": {"lexical_any": {"estimate": -0.25, "ci_95": [-0.5, 0.0]}},
        } for model in ("openai/gpt-4.1-mini", "google/gemini-2.5-flash-lite", "anthropic/claude-haiku-4.5")]
        counts, contrast = render_tables(reports, ["negative_correction"])
        self.assertIn("Negative & 7/3/2 & 7/3/2 & 7/3/2", counts)
        self.assertIn("-25.0 & [-50.0, +0.0]", contrast)
