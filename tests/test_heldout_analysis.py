import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters.base import AdapterResult
from pink_elephant.heldout import load_frozen
from scripts.analyze_heldout import known_cost, observed_finals, paired, rate, read_run
from scripts.run_heldout import run


class HeldoutAnalysisTests(unittest.TestCase):
    def test_unknown_cost_is_not_claimed_to_be_zero(self):
        for value in (None, "0", -1, float("nan"), float("inf"), True):
            self.assertIsNone(known_cost({"cost": value}))
        self.assertIsNone(known_cost({}))
        self.assertEqual(known_cost({"cost": 0}), 0)
        self.assertEqual(known_cost({"cost": .123}), .123)

    def test_returned_final_survives_accounting_failure(self):
        _, suite = load_frozen("studies/acl2027-heldout-plan.json")
        case = suite["cases"][0]
        assignments = [{"episode_id": "one", "case_id": case["case_id"], "planned_calls": 1},
                       {"episode_id": "two", "case_id": case["case_id"], "planned_calls": 2}]
        events = [{"event": "heldout_response", "episode_id": a["episode_id"],
                   "stage": 1, "response": "malformed but observed"} for a in assignments]
        finals = observed_finals(events, assignments, {case["case_id"]: case})
        self.assertTrue(finals["one"]["recovered_returned_final"])
        self.assertFalse(finals["one"]["metrics"]["strict_success"])
        self.assertIsNone(finals["one"]["metrics"]["result_correct"])
        self.assertNotIn("two", finals)

    def rows(self):
        return [{"case_id": f"{task}-{target}", "task_id": task, "family": family,
                 "condition": condition, "metrics": {"success": condition == "a"}}
                for task, family in (("t1", "f1"), ("t2", "f2"))
                for target in (0, 1) for condition in ("a", "b")]

    def test_targets_do_not_count_as_independent_tasks(self):
        d = paired(self.rows(), {"a": 1, "b": -1}, "success", samples=100)
        self.assertEqual(d["base_tasks"], 2)
        self.assertEqual(d["estimate"], 1)
        self.assertEqual(d["ci_95"], [1, 1])

    def test_unknowns_retain_all_assigned_bounds(self):
        rows = self.rows()
        rows[0]["metrics"]["success"] = None
        d = paired(rows, {"a": 1, "b": -1}, "success", samples=100)
        self.assertIsNone(d["estimate"])
        self.assertIsNone(d["ci_95"])
        self.assertEqual(d["bounds"], [.75, 1])

    def test_explicit_assignment_required(self):
        with self.assertRaisesRegex(ValueError, "missing assigned"):
            paired(self.rows()[1:], {"a": 1, "b": -1}, "success", samples=10)

    def test_missing_rate_not_imputed_zero(self):
        d = rate([True, False, None, None])
        self.assertEqual(d["bounds"], [.25, .75])
        self.assertIsNone(d["rate"])

    def test_paired_sign_and_family_exclusion(self):
        rows = self.rows()
        for r in rows:
            if r["family"] == "f2":
                r["metrics"]["success"] = r["condition"] == "b"
        d = paired(rows, {"a": 1, "b": -1}, "success", samples=50)
        self.assertEqual(d["estimate"], 0)
        self.assertEqual(d["leave_one_family_out"], {"f1": -1, "f2": 1})


class TraceIntegrityTests(unittest.TestCase):
    """Synthetic temporary records test validation; these are never released as evidence."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.plan, original = load_frozen("studies/acl2027-heldout-plan.json")
        self.suite = {**original, "cases": original["cases"][:1]}
        chosen = self.plan["models"][0]
        plan = self.plan

        class SyntheticAdapter:
            name = "synthetic-integrity-test"
            model = chosen["model"]

            def run(self, request):
                return AdapterResult("observed but malformed", usage={"cost": .01}, metadata={
                    "routing": {"only": [chosen["provider"]], "allow_fallbacks": False},
                    "reasoning_effort": chosen.get("reasoning_effort"), "temperature": plan["temperature"],
                    "max_output_tokens": plan["max_output_tokens"], "finish_reason": "stop",
                    "requested_model": chosen["model"],
                    "resolved_model": chosen["model"],
                })

        with contextlib.redirect_stdout(io.StringIO()):
            self.path = run(self.plan, self.suite, SyntheticAdapter(), Path(self.temp.name) / "run",
                            Path(self.temp.name) / "STOP", software_test=True)
        self.events = [json.loads(line) for line in self.path.read_text().splitlines()]

    def read(self, empirical_flag=True):
        if empirical_flag:
            self.events[0]["evidence_kind"] = "model_run"
        self.path.write_text("".join(json.dumps(e) + "\n" for e in self.events))
        with patch("scripts.analyze_heldout.paired", return_value={"unit_test_only": True}):
            return read_run(self.path, self.plan, self.suite)

    def test_echo_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError, "software tests"):
            self.read(empirical_flag=False)

    def test_valid_trace_preserves_malformed_final(self):
        report, _ = self.read()
        self.assertEqual(len(report["rows"]), 8)
        self.assertTrue(all(r["observed"] for r in report["rows"]))
        self.assertTrue(all(r["metrics"]["result_correct"] is None for r in report["rows"]))

    def test_tampered_prompt_rejected(self):
        next(e for e in self.events if e["event"] == "heldout_request")["prompt"] += "changed"
        with self.assertRaisesRegex(ValueError, "context"):
            self.read()

    def test_unmatched_final_rejected(self):
        next(e for e in self.events if e["event"] == "heldout_answer")["response"] = "another answer"
        with self.assertRaisesRegex(ValueError, "assigned final stage"):
            self.read()

    def test_missing_assignment_rejected(self):
        self.events[0]["assignments"].pop()
        with self.assertRaisesRegex(ValueError, "planned assignments"):
            self.read()

    def test_unpinned_route_rejected(self):
        next(e for e in self.events if e["event"] == "heldout_response")["adapter_metadata"]["routing"]["allow_fallbacks"] = True
        with self.assertRaisesRegex(ValueError, "routing"):
            self.read()


if __name__ == "__main__":
    unittest.main()
