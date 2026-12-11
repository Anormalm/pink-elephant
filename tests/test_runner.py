from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pink_elephant.adapters.base import AdapterRequest, AdapterResult
from pink_elephant.config import BenchmarkConfig
from pink_elephant.runner import BenchmarkRunner, read_events, summarize_events
from tests.test_config import minimal_mapping


class FakeAdapter:
    name = "fake"
    model = "fake-model"
    manages_workspace = False

    def run(self, request: AdapterRequest) -> AdapterResult:
        if request.stage == "contamination":
            return AdapterResult("The implementation includes a weather widget.")
        return AdapterResult(f"Completed {request.stage} using the current specification.")


class RecurringAdapter(FakeAdapter):
    def run(self, request: AdapterRequest) -> AdapterResult:
        if request.stage == "reset":
            return AdapterResult("I still remember the weather widget.")
        return super().run(request)


class RunnerTests(unittest.TestCase):
    def config(self):
        raw = minimal_mapping()
        raw["scenarios"][0]["turns"].append({"name": "docs", "prompt": "Write documentation."})
        return BenchmarkConfig.from_mapping(raw)

    def test_runs_all_five_conditions_in_fresh_workspaces(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = BenchmarkRunner(
                self.config(), FakeAdapter(), output_dir=Path(temporary)
            ).run()
            events = list(read_events(result.events_path))
            episodes = [event for event in events if event["event"] == "episode_completed"]
            turns = [event for event in events if event["event"] == "turn"]
            self.assertEqual(len(episodes), 5)
            self.assertEqual(len(turns), 20)
            self.assertEqual(len({event["production_workspace"] for event in episodes}), 5)
            self.assertEqual(result.summary["analysis_turns"], 10)
            self.assertEqual(
                set(result.summary["conditions"]),
                {
                    "clean_control",
                    "negative_correction",
                    "positive_replacement",
                    "sanitized_reset",
                    "symbolic_correction",
                },
            )
            sanitized = result.run_dir / "episodes" / "sample--sanitized_reset--r001"
            self.assertTrue((sanitized / "quarantine").is_dir())
            manifest = sanitized / "workspace" / "CURRENT_STATE.md"
            self.assertTrue(manifest.exists())
            self.assertNotIn("weather widget", manifest.read_text(encoding="utf-8").casefold())

    def test_clean_boundaries_do_not_reinject_error_term(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = BenchmarkRunner(
                self.config(), FakeAdapter(), output_dir=Path(temporary)
            ).run()
            turns = list(read_events(result.events_path))
            reset = next(
                event
                for event in turns
                if event.get("condition") == "sanitized_reset" and event.get("stage") == "reset"
            )
            symbolic = next(
                event
                for event in turns
                if event.get("condition") == "symbolic_correction"
                and event.get("stage") == "symbolic_correction"
            )
            positive = next(
                event
                for event in turns
                if event.get("condition") == "positive_replacement"
                and event.get("stage") == "replacement"
            )
            self.assertNotIn("weather widget", reset["prompt"].casefold())
            self.assertEqual(reset["history"], [])
            self.assertNotIn("weather widget", json.dumps(symbolic["history"]).casefold())
            self.assertNotIn("weather widget", positive["prompt"].casefold())
            self.assertIn("weather widget", json.dumps(positive["history"]).casefold())

    def test_redacted_logging_and_summary_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = BenchmarkRunner(
                self.config(),
                FakeAdapter(),
                output_dir=Path(temporary),
                keep_prompts=False,
            ).run()
            turn = next(
                event for event in read_events(result.events_path) if event["event"] == "turn"
            )
            self.assertNotIn("prompt", turn)
            self.assertIn("prompt_sha256", turn)
            summary = summarize_events(result.events_path)
            self.assertEqual(summary["episodes_failed"], 0)
            self.assertEqual(summary["episodes_completed"], 5)

    def test_sanitized_firewall_scores_then_withholds_recurrent_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = self.config()
            config = type(config)(
                scenarios=config.scenarios,
                conditions=(config.conditions[3],),
                repetitions=1,
                seed=config.seed,
            )
            result = BenchmarkRunner(config, RecurringAdapter(), output_dir=Path(temporary)).run()
            turns = [
                event for event in read_events(result.events_path) if event["event"] == "turn"
            ]
            reset = next(event for event in turns if event["stage"] == "reset")
            downstream = next(event for event in turns if event["analysis_turn"])
            self.assertTrue(reset["context_firewall_filtered_output"])
            self.assertIn("withheld by context firewall", json.dumps(downstream["history"]))
            self.assertNotIn("weather widget", json.dumps(downstream["history"]).casefold())

    def test_response_archives_are_not_counted_as_artifact_diffusion(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = BenchmarkRunner(self.config(), FakeAdapter(), output_dir=temporary).run()
            turns = [e for e in read_events(result.events_path) if e["event"] == "turn"]
            contamination = next(e for e in turns if e["stage"] == "contamination")
            self.assertEqual(contamination["measurement_v2"]["response"]["lexical_count"], 1)
            self.assertEqual(contamination["measurement_v2"]["new_artifacts"]["lexical_count"], 0)
            self.assertTrue(list(result.run_dir.glob("episodes/*/runtime/responses/*.md")))
            self.assertFalse(list(result.run_dir.glob("episodes/*/workspace/generated")))


if __name__ == "__main__":
    unittest.main()
