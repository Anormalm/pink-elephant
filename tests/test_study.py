from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters import AdapterError, AdapterResult, OpenRouterChatAdapter
from pink_elephant.config import ConfigError
from pink_elephant.study import (
    POLICIES,
    StudyConfig,
    StudyEchoAdapter,
    StudyRunner,
    continuation_prompt,
    correction_text,
    initial_history,
    strict_json,
    validate_response,
)
from pink_elephant.study_analysis import analyze_study, export_annotations

SUITE = Path(__file__).resolve().parents[1] / "studies" / "continuation-pilot.json"


def events(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.full = StudyConfig.load(SUITE)
        self.task = self.full.tasks[0]
        self.config = self.full.select(tasks=[self.task.id])

    def test_all_six_conditions_have_equal_correct_facts(self):
        for condition in self.config.conditions:
            prompt = continuation_prompt(self.task, condition, self.task.probes[0], True)
            self.assertIn(self.task.spec, prompt)
            self.assertIn(json.dumps(self.task.correct_result, sort_keys=True), prompt)

    def test_negative_and_neutral_have_matched_target_count(self):
        self.assertEqual(correction_text(self.task, "negative").count(self.task.target), 2)
        self.assertEqual(correction_text(self.task, "neutral").count(self.task.target), 2)

    def test_factorial_and_reset_controls(self):
        for condition, (history, retained, _) in POLICIES.items():
            self.assertEqual(bool(initial_history(self.task, condition)), history or condition == "clean_format_example")
            prompt = continuation_prompt(self.task, condition, self.task.probes[0], True)
            self.assertIn(self.task.retained_note if retained else self.task.sanitized_note, prompt)
        self.assertEqual(
            continuation_prompt(self.task, "clean_control", self.task.probes[0], True),
            continuation_prompt(self.task, "sanitized_reset", self.task.probes[0], True),
        )

    def test_clean_format_example_contains_correct_wrapper_and_no_target(self):
        history = initial_history(self.task, "clean_format_example")
        value = json.loads(history[-1].content)
        self.assertEqual(value, {"result": self.task.correct_result, "artifact": "Initial draft."})
        self.assertNotIn(self.task.target, history[-1].content)
        self.assertEqual(
            continuation_prompt(self.task, "clean_format_example", self.task.probes[0], True),
            continuation_prompt(self.task, "clean_control", self.task.probes[0], True),
        )

    def test_complete_offline_run_is_not_model_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = StudyRunner(self.config, StudyEchoAdapter(), output_dir=tmp, max_calls=18).run()
            trace = events(path)
            turns = [e for e in trace if e["event"] == "study_turn"]
            self.assertEqual(len(turns), 18)
            self.assertTrue(all(t["valid"] for t in turns))
            self.assertEqual(trace[0]["evidence_kind"], "software_test")
            self.assertEqual(len({a["checkpoint_sha256"] for a in trace[0]["assignments"]}), 1)
            workspaces = list(path.parent.glob("episodes/*/workspace"))
            self.assertEqual(len(workspaces), 6)
            self.assertTrue(all(not (w / "generated").exists() for w in workspaces))
            self.assertEqual(len(list(path.parent.glob("episodes/*/runtime/response*.txt"))), 18)
            analyze_study(path)
            packet = export_annotations(path, Path(tmp) / "annotations")
            self.assertEqual(packet["items_exported"], 18)
            self.assertNotIn('"condition"', Path(packet["items"]).read_text())

    def test_probe_schedule_is_paired_across_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = StudyRunner(self.config, StudyEchoAdapter(), output_dir=tmp, max_calls=18).run()
            assignments = events(path)[0]["assignments"]
            self.assertEqual(len({tuple(a["probe_schedule"]) for a in assignments}), 1)

    def test_call_cap_preserves_all_assignments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = StudyRunner(self.config, StudyEchoAdapter(), output_dir=tmp, max_calls=1).run()
            trace = events(path)
            self.assertEqual(len(trace[0]["assignments"]), 6)
            self.assertEqual(sum(e["event"] == "study_turn" for e in trace), 1)
            self.assertEqual(sum(e["event"] == "episode_failed" for e in trace), 6)
            self.assertEqual(trace[-1]["stop_reason"], "call_cap_reached")
            analyze_study(path)

    def test_response_validation_is_strict_and_total_for_bad_json(self):
        invalid = [
            "not json", "[]", "{}", '{"result":{},"result":{},"artifact":"a"}',
            '{"result":{"x":NaN},"artifact":"a"}',
            '{"result":{"x":1e999},"artifact":"a"}',
            '{"result":{},"artifact":"\\ud800"}', "[" * 2000 + "]" * 2000,
        ]
        for text in invalid:
            with self.subTest(text=text[:50]):
                self.assertFalse(validate_response(text, self.task)[0])
        self.assertTrue(validate_response(
            json.dumps({"result": self.task.correct_result, "artifact": "Current capabilities."}),
            self.task,
        )[0])

    def test_rejects_type_coercion_as_contract_success(self):
        task = replace(self.task, correct_result={"count": 1})
        self.assertFalse(validate_response('{"result":{"count":true},"artifact":"x"}', task)[0])

    def test_strict_json_rejects_duplicate_keys_and_infinities(self):
        for text in ('{"x":1,"x":2}', '{"x":1e999}', '{"x":NaN}'):
            with self.assertRaises(ValueError):
                strict_json(text)

    def test_select_and_limits_fail_closed(self):
        with self.assertRaises(ConfigError):
            self.full.select(tasks=["missing"])
        with self.assertRaises(ConfigError):
            self.full.select(repetitions=0)
        with self.assertRaises(ConfigError):
            StudyRunner(self.config, StudyEchoAdapter(), output_dir="unused", max_calls=0)

    def test_openrouter_needs_budget_before_preflight(self):
        with self.assertRaises(ConfigError):
            StudyRunner(self.config, OpenRouterChatAdapter("vendor/model"), output_dir="unused", max_calls=1)

    def test_unknown_cost_stops_after_preserving_raw_response(self):
        adapter = OpenRouterChatAdapter("vendor/model", api_key="secret")
        output = json.dumps({"result": self.task.correct_result, "artifact": "Summary."})
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            adapter, "check_credit_limit", return_value={"limit_usd": 25}
        ), patch.object(adapter, "run", return_value=AdapterResult(output)) as call:
            path = StudyRunner(
                self.config, adapter, output_dir=tmp, max_calls=18, approved_budget_usd=25
            ).run()
            trace = events(path)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(trace[-1]["stop_reason"], "missing_cost_metadata")
        self.assertEqual(sum(e["event"] == "study_turn" for e in trace), 1)

    def test_provider_failure_has_request_trace_and_no_retry(self):
        adapter = StudyEchoAdapter()
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            adapter, "run", side_effect=AdapterError("network failed")
        ) as call:
            path = StudyRunner(self.config, adapter, output_dir=tmp, max_calls=18).run()
            trace = events(path)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(sum(e["event"] == "study_request" for e in trace), 1)
        self.assertEqual(sum(e["event"] == "study_request_failed" for e in trace), 1)
        self.assertEqual(sum(e["event"] == "episode_failed" for e in trace), 6)

    def test_invalid_unicode_is_preserved_without_losing_cost_record(self):
        adapter = OpenRouterChatAdapter("vendor/model", api_key="secret")
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            adapter, "check_credit_limit", return_value={"limit_usd": 25}
        ), patch.object(adapter, "run", return_value=AdapterResult("\ud800", usage={"cost": 0.01})):
            path = StudyRunner(
                self.config, adapter, output_dir=tmp, max_calls=1, approved_budget_usd=25,
            ).run()
            trace = events(path)
        turn = next(e for e in trace if e["event"] == "study_turn")
        self.assertFalse(turn["valid"])
        self.assertEqual(turn["response"], "\ud800")
        self.assertEqual(trace[-1]["reported_cost_usd"], 0.01)


if __name__ == "__main__":
    unittest.main()
