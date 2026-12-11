import unittest

from pink_elephant.study import StudyConfig, canonical
from scripts.audit_acl_evidence import aggregate, diagnose, task_contrast


class EvidenceAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task = StudyConfig.load("studies/continuation-pilot.json").tasks[0]

    def response(self, result=None, artifact="Current capability."):
        return canonical({"result": self.task.correct_result if result is None else result, "artifact": artifact})

    def test_boundary_format_is_not_a_result_error(self):
        d = diagnose("```json\n" + self.response() + "\n```", self.task)
        self.assertEqual(d["category"], "fence_only")
        self.assertEqual(d["result_status"], "correct")

    def test_unparseable_result_remains_unknown(self):
        d = diagnose(self.response() + "}", self.task)
        self.assertEqual(d["result_status"], "unknown")
        self.assertIsNone(d["target_in_result"])
        self.assertEqual(aggregate([d])["result"], {"correct": 0, "incorrect": 0, "unknown": 1})

    def test_duplicate_json_keys_are_not_repaired(self):
        d = diagnose('{"result": {}, "result": {}, "artifact": "ok"}', self.task)
        self.assertEqual(d["category"], "unparseable_after_fence")

    def test_content_error_is_not_excused_by_fences(self):
        d = diagnose("```json\n" + self.response(self.task.faulty_result) + "\n```", self.task)
        self.assertEqual(d["category"], "parsed_contract_failure")
        self.assertEqual(d["result_status"], "incorrect")
        self.assertTrue(d["target_in_result"])

    def test_artifact_match_does_not_become_result_error(self):
        d = diagnose(self.response(artifact="No " + self.task.target), self.task)
        self.assertEqual(d["category"], "strict_valid")
        self.assertTrue(d["target_in_artifact"])
        self.assertFalse(d["target_in_result"])

    def test_nonobject_and_missing_result_are_unknown(self):
        for response in ('[]', '{"artifact": "ok"}'):
            d = diagnose(response, self.task)
            self.assertEqual(d["category"], "parsed_contract_failure")
            self.assertEqual(d["result_status"], "unknown")

    def test_first_turn_and_episode_are_distinct(self):
        rows = [{"task_id": "a", "task_family": "f", "condition": c, "repetition": 1,
                 "turn_index": i, "raw_target_hit": c == "negative_correction" and i == 2}
                for c in ("negative_correction", "neutral_exposure") for i in (1, 2, 3)]
        self.assertEqual(task_contrast(rows)["estimate"], 1)
        self.assertEqual(task_contrast(rows, first_only=True)["estimate"], 0)

    def test_missing_pair_is_not_imputed_zero(self):
        rows = [{"task_id": "a", "task_family": "f", "condition": "negative_correction",
                 "repetition": 1, "turn_index": 1, "raw_target_hit": True}]
        with self.assertRaisesRegex(ValueError, "unpaired"):
            task_contrast(rows)
