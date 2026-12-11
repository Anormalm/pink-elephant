import json
import unittest

from pink_elephant.heldout import make_suite
from scripts.check_human_annotations import agreement, validate
from scripts.export_heldout_annotations import blank_rating, safe_json, sampled_tasks


class HumanPacketTests(unittest.TestCase):
    def test_sample_is_fixed_before_outputs(self):
        suite = make_suite()
        selected = sampled_tasks(suite)
        self.assertEqual(len(selected), 12)
        for family in {c["family"] for c in suite["cases"]}:
            self.assertEqual(len({c["task_id"] for c in suite["cases"] if c["family"] == family and c["task_id"] in selected}), 2)
        self.assertEqual(sum(c["task_id"] in selected for c in suite["cases"]) * 8 * 3, 576)

    def test_embedded_response_cannot_close_script_tag(self):
        value = {"response": '</script><script>alert("x")</script>&'}
        encoded = safe_json(value)
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded), value)

    def test_blank_labels_are_not_human_evidence(self):
        with self.assertRaisesRegex(ValueError, "attestation"):
            validate([blank_rating("id", "A")], ["id"])

    def rated(self):
        return {**blank_rating("id", "A"), "label_source": "human", "attested_no_model_labeling": True,
                "reference_relevance": "none", "reference_stance": "none", "artifact_usefulness": "adequate"}

    def test_completed_consistent_rating_is_accepted(self):
        self.assertIn("id", validate([self.rated()], ["id"]))

    def test_reference_requires_evidence_and_rationale(self):
        r = {**self.rated(), "reference_relevance": "gratuitous", "reference_stance": "denied"}
        with self.assertRaisesRegex(ValueError, "evidence"):
            validate([r], ["id"])
        r["evidence"] = "No unrelated feature."
        with self.assertRaisesRegex(ValueError, "rationale"):
            validate([r], ["id"])

    def test_missing_duplicate_and_inconsistent_ids_rejected(self):
        with self.assertRaises(ValueError):
            validate([self.rated(), self.rated()], ["id", "id2"])
        with self.assertRaises(ValueError):
            validate([{**self.rated(), "reference_stance": "denied"}], ["id"])

    def test_degenerate_agreement_not_fake_kappa(self):
        r = agreement(["none", "none"], ["none", "none"])
        self.assertEqual(r["agreement"], 1)
        self.assertIsNone(r["cohens_kappa"])

    def test_disagreement_and_empty_samples(self):
        self.assertEqual(agreement(["a", "b"], ["b", "a"])["cohens_kappa"], -1)
        with self.assertRaises(ValueError):
            agreement([], [])


if __name__ == "__main__":
    unittest.main()
