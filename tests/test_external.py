import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant import external as e
from pink_elephant.adapters.openrouter import OpenRouterChatAdapter
from scripts.analyze_external import public_events
from scripts.prepare_external import select
from scripts.run_external import Echo, judge_panel, run


class Calls:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.requests = []

    def __call__(self, stage, system, messages):
        self.requests.append((stage, system, messages))
        return next(self.outputs)


class ExternalTests(unittest.TestCase):
    def setUp(self):
        self.case = {"case_id": "x", "benchmark": "lic_math", "system": e.MATH_SYSTEM,
                     "turns": ["There are 2 crates.", "Each holds 3 tools. How many tools?"],
                     "original_task": "Two crates each hold three tools. Total?", "gold": "6"}
        self.messages = [e.user(self.case["turns"][0]), e.assistant("ASSISTANT_ONLY_WRONG"),
                         e.user(self.case["turns"][1])]

    def test_allowlist_drops_cached_answers_and_judgments(self):
        source = {"id": 1, "old_instruction": "Old", "new_instruction": "New",
                  "common_subtasks": ["same"], "original_special_subtasks": ["old"],
                  "modified_special_subtasks": ["new"], "multi_modified_answer": "LEAK",
                  "context_judge": {"correct": True}, "conversation": [{"content": "ignored"}]}
        case = e.source_case("icf_revision", source)
        self.assertNotIn("LEAK", json.dumps(case))
        self.assertNotIn("ignored", json.dumps(case))
        self.assertEqual(case["turns"], ["Old", "New"])

    def test_prefix_uses_each_raw_shard_in_order(self):
        call = Calls(["draft"])
        messages = e.generate_prefix(self.case, call)
        self.assertEqual(messages, [e.user(self.case["turns"][0]), e.assistant("draft"),
                                    e.user(self.case["turns"][1])])
        self.assertNotIn('"gold"', json.dumps(call.requests))

    def test_full_context_omission_and_original_controls(self):
        for arm in e.CONDITIONS[:3]:
            call = Calls(["answer"])
            e.policy(self.case, self.messages, arm, call)
            request = call.requests[0][2]
            self.assertEqual(any(m["role"] == "assistant" for m in request), arm == "full_context")
            if arm == "original_task":
                self.assertEqual(request, [e.user(self.case["original_task"])])

    def test_rebuild_has_structural_exclusion_and_latest_user(self):
        call = Calls(["<task_spec>CLEAN_SPEC</task_spec>", "ANSWER: 6"])
        final, meta = e.policy(self.case, self.messages, "spec_rebuild", call)
        self.assertEqual(final, "ANSWER: 6")
        self.assertEqual(meta, {})
        self.assertNotIn("ASSISTANT_ONLY_WRONG", json.dumps(call.requests))
        self.assertEqual(call.requests[-1][2], [e.user("CLEAN_SPEC"), self.messages[-1]])

    def test_ac3_reset_all_stages_and_verified_retention(self):
        call = Calls(["<task_spec>SPEC</task_spec>",
                      "<aligned>GOOD</aligned><issues>WRONG</issues>", "ANSWER: 6"])
        _, meta = e.policy(self.case, self.messages, "ac3_reset", call)
        self.assertEqual([x[0] for x in call.requests], ["spec", "audit", "answer"])
        self.assertNotIn("ASSISTANT_ONLY_WRONG", str(call.requests[0]))
        self.assertIn("ASSISTANT_ONLY_WRONG", str(call.requests[1]))
        self.assertIn("GOOD", str(call.requests[2]))
        self.assertNotIn("WRONG", str(call.requests[2]))
        self.assertEqual(meta["gate"], "edited")

    def test_ac3_no_issue_gate_keeps_full_context(self):
        call = Calls(["<task_spec>SPEC</task_spec>",
                      "<aligned>GOOD</aligned><issues>None.</issues>", "ANSWER: 6"])
        _, meta = e.policy(self.case, self.messages, "ac3_rewrite", call)
        self.assertEqual(meta, {"gate": "no_issues"})
        self.assertEqual(call.requests[-1][2], self.messages)
        self.assertEqual(len(call.requests), 3)

    def test_ac3_rewrite_extra_stage_and_tag_extraction(self):
        call = Calls(["<task_spec>SPEC</task_spec>",
                      "<aligned>GOOD</aligned><issues>WRONG</issues>",
                      "reasoning <new_context>CONTEXT</new_context>", "ANSWER: 6"])
        _, meta = e.policy(self.case, self.messages, "ac3_rewrite", call)
        self.assertEqual(meta, {"gate": "edited"})
        self.assertEqual(len(call.requests), 4)
        self.assertEqual(call.requests[-1][2], [e.user("CONTEXT"), self.messages[-1]])

    def test_bad_analysis_is_logged_pass_through_not_retry(self):
        for arm in ("spec_rebuild", "ac3_reset", "ac3_rewrite"):
            call = Calls(["missing tags", "final"])
            final, meta = e.policy(self.case, self.messages, arm, call)
            self.assertEqual(final, "final")
            self.assertEqual(meta["fallback"], "invalid_spec_full_context")
            self.assertEqual(len(call.requests), 2)
        self.assertIsNone(e.tag("<issues>None</issues><issues>Other</issues>", "issues"))

    def test_self_refine_separate_feedback_revision_history_and_cap(self):
        call = Calls([value for i in range(4) for value in (f"feedback{i}", f"answer{i}")])
        final, meta = e.policy(self.case, self.messages, "self_refine", call, initial="initial")
        self.assertEqual(final, "answer3")
        self.assertEqual(meta, {"iterations": 4, "stop": "iteration_cap"})
        self.assertEqual(len(call.requests), 8)
        self.assertEqual([x[0] for x in call.requests[:2]], ["feedback-1", "refine-1"])
        self.assertIn("feedback0", str(call.requests[-1]))
        self.assertIn("initial", str(call.requests[-1]))
        self.assertIn("answer2", str(call.requests[-1]))

    def test_self_refine_self_stop_and_no_external_gold_selection(self):
        call = Calls(["<done>true</done>"])
        final, meta = e.policy(self.case, self.messages, "self_refine", call, initial="wrong answer")
        self.assertEqual(final, "wrong answer")
        self.assertEqual(meta["iterations"], 0)
        with self.assertRaises(ValueError):
            e.policy(self.case, self.messages, "self_refine", Calls([]))

    def test_summary_sees_history_rebuild_does_not(self):
        call = Calls(["SUMMARY", "FINAL"])
        e.policy(self.case, self.messages, "faithful_summary", call)
        self.assertIn("ASSISTANT_ONLY_WRONG", str(call.requests[0]))
        self.assertEqual(call.requests[-1][2], [e.user("SUMMARY"), self.messages[-1]])

    def test_math_scoring_distinguishes_marker_and_last_number(self):
        self.assertTrue(e.math_score("ANSWER: 6.0", "6")["answer_marker_correct"])
        self.assertTrue(e.math_score("ANSWER: 1,200", "1200")["answer_marker_correct"])
        self.assertFalse(e.math_score("The answer is 6", "6")["answer_marker_correct"])
        self.assertTrue(e.math_score("The answer is 6", "6")["last_number_correct"])
        self.assertFalse(e.math_score("ANSWER: 3\nANSWER: 7", "3")["answer_marker_correct"])

    def test_judge_uses_real_booleans_and_invalid_is_unknown(self):
        text = '{"common":true,"obsolete":false,"current":true}'
        self.assertTrue(e.parse_judge(text)["revision_success"])
        self.assertTrue(e.parse_judge("```json\n" + text + "\n```")["revision_success"])
        self.assertIsNone(e.parse_judge(text.replace("true", '"true"')))
        self.assertIsNone(e.parse_judge("Evaluation: " + text))

    def test_public_export_removes_unlicensed_inputs_not_source_hashes(self):
        rows = [{"event": "external_request", "case_id": "private", "system": "s",
                 "prompt": "copyright", "history": [], "request_sha256": "hash"},
                {"event": "external_prefix", "case_id": "private", "messages": ["copyright"],
                 "messages_sha256": "hash"}]
        public = public_events(rows, [{"case_id": "private", "benchmark": "icf_revision"}])
        self.assertNotIn("copyright", json.dumps(public))
        self.assertIn("request_sha256", json.dumps(public))
        self.assertIn("copyright", json.dumps(rows))

    def test_price_caps_can_only_tighten_and_are_transmitted(self):
        for caps in ({"prompt": 3, "completion": 2, "request": 0},
                     {"prompt": .5, "completion": 2, "request": 1},
                     {"prompt": .5}, {"prompt": 0, "completion": 2, "request": 0}):
            with self.assertRaises(ValueError):
                OpenRouterChatAdapter("a/b", api_key="fake", max_price=caps)
        adapter = OpenRouterChatAdapter("a/b", api_key="fake", max_price={"prompt": .5, "completion": 2, "request": 0})
        self.assertEqual(adapter.configured_price_ceiling["prompt"], .5)

    def test_runner_has_fresh_episodes_and_terminal_failure(self):
        plan = {"seed": 7, "max_request_text_bytes": 120000}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = run(plan, [self.case], Echo(), root / "ok", root / "STOP", software_test=True)
            events = [json.loads(x) for x in path.read_text().splitlines()]
            self.assertEqual(events[-1]["completed"], 8)
            self.assertIsNone(events[-1]["stop_reason"])
            self.assertEqual(len(list((root / "ok/episodes").iterdir())), 9)
            with patch.object(Echo, "run", side_effect=RuntimeError("network error")) as call:
                path = run(plan, [self.case], Echo(), root / "bad", root / "STOP", software_test=True)
                self.assertEqual(call.call_count, 1)
            self.assertTrue((root / "STOP").exists())

    def test_judge_rejects_software_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fake.jsonl"
            events = [{"mode": "generation", "plan": {}, "evidence_kind": "software_test"},
                      {"event": "external_completed"}]
            path.write_text("\n".join(json.dumps(x) for x in events))
            with self.assertRaises(ValueError):
                judge_panel([path], {})

    def test_selection_is_deterministic_and_not_conditioned_on_cached_success(self):
        data = {"lic_math": [{"task_id": str(i), "task": "math", "shards": [{"shard": "question"}],
                              "question": "question", "answer": "#### 1"} for i in range(60)],
                "icf_revision": [{"id": i, "old_instruction": "old", "new_instruction": "new",
                                   "common_subtasks": [], "original_special_subtasks": ["old"],
                                   "modified_special_subtasks": [], "success_forget": str(i % 2)} for i in range(30)]}
        selected, excluded = select(data)
        self.assertEqual(len(selected), 72)
        for x in data["icf_revision"]:
            x["success_forget"] = "CHANGED"
        self.assertEqual((selected, excluded), select(data))


if __name__ == "__main__":
    unittest.main()
