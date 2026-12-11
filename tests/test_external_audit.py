"""Synthetic, in-memory audit fixtures only; never empirical model evidence."""
import copy
import unittest

from pink_elephant import external as e
from scripts.analyze_external import Replay, audit_generation, public_events, request_payload


class ExternalAuditTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"temperature": .2, "max_output_tokens": 2048,
                     "max_price": {"prompt": .5, "completion": 2, "request": 0},
                     "models": [{"model": "test/model", "provider": "test"}]}
        self.meta = {"requested_model": "test/model", "temperature": .2, "max_output_tokens": 2048,
                     "routing": {"only": ["test"], "max_price": self.plan["max_price"],
                                 "allow_fallbacks": False}, "reasoning_effort": None}
        self.case = {"case_id": "case", "benchmark": "lic_math", "system": e.MATH_SYSTEM,
                     "turns": ["A crate.", "There are six tools in the crate. How many?"],
                     "original_task": "There are six tools. How many?", "gold": "6"}

    def fixture(self):
        events = [{"event": "external_started", "model": "test/model", "mode": "generation"}]

        def callback(arm):
            def call(stage, system, messages):
                payload = request_payload(system, messages)
                common = {"case_id": "case", "condition": arm, "stage": stage}
                events.append({"event": "external_request", **common, **payload,
                               "request_sha256": e.digest(payload)})
                value = {"spec": "<task_spec>spec</task_spec>",
                         "audit": "<aligned>None</aligned><issues>bad assumption</issues>",
                         "rewrite": "<new_context>clean</new_context>",
                         "feedback-1": "<done>true</done>"}.get(stage, "ANSWER: 6")
                events.append({"event": "external_response", **common, "response": value,
                               "adapter_metadata": copy.deepcopy(self.meta)})
                return value
            return call
        messages = e.generate_prefix(self.case, callback("prefix"))
        events.append({"event": "external_prefix", "case_id": "case", "messages": messages,
                       "messages_sha256": e.digest(messages)})
        initial = None
        for arm in e.CONDITIONS:
            final, meta = e.policy(self.case, messages, arm, callback(arm), initial=initial)
            if arm == "full_context":
                initial = final
            events.append({"event": "external_answer", "case_id": "case", "condition": arm,
                           "response": final, "policy_metadata": meta})
        events.append({"event": "external_completed", "stop_reason": None})
        return events

    def test_full_algorithm_replay(self):
        rows, answers, replay = audit_generation(self.fixture(), self.plan, [self.case])
        self.assertEqual(len(answers), 8)
        self.assertTrue(all(r["metrics"]["answer_marker_correct"] for r in rows))
        self.assertEqual(replay.used, set(replay.requests))

    def test_request_tampering_is_rejected(self):
        events = self.fixture()
        request = next(x for x in events if x["event"] == "external_request")
        request["prompt"] = "tampered"
        with self.assertRaises(ValueError):
            audit_generation(events, self.plan, [self.case])

    def test_wrong_provider_or_price_is_rejected(self):
        events = self.fixture()
        response = next(x for x in events if x["event"] == "external_response")
        response["adapter_metadata"]["routing"]["only"] = ["other"]
        with self.assertRaises(ValueError):
            Replay(events, self.plan)

    def test_response_cannot_be_substituted_for_final(self):
        events = self.fixture()
        answer = next(x for x in events if x["event"] == "external_answer")
        answer["response"] = "invented answer"
        with self.assertRaises(ValueError):
            audit_generation(events, self.plan, [self.case])

    def test_complete_run_cannot_omit_a_final(self):
        events = self.fixture()
        answer = next(x for x in events if x["event"] == "external_answer")
        events.remove(answer)
        with self.assertRaises(ValueError):
            audit_generation(events, self.plan, [self.case])

    def test_stopped_run_keeps_assigned_unknowns(self):
        events = self.fixture()[:1] + [{"event": "external_completed", "stop_reason": "failed"}]
        rows, answers, _ = audit_generation(events, self.plan, [self.case])
        self.assertFalse(answers)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["metrics"]["answer_marker_correct"] is None for r in rows))

    def test_redacted_requests_can_be_replayed_from_source(self):
        events = public_events(self.fixture(), [{"case_id": "case", "benchmark": "icf_revision"}])
        rows, _, _ = audit_generation(events, self.plan, [self.case])
        self.assertEqual(len(rows), 8)

    def test_duplicate_stage_is_rejected(self):
        events = self.fixture()
        events.insert(2, copy.deepcopy(events[1]))
        with self.assertRaises(ValueError):
            Replay(events, self.plan)


if __name__ == "__main__":
    unittest.main()
