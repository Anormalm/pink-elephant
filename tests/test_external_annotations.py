import unittest

from scripts.check_external_annotations import validate
from scripts.export_external_annotations import FIELDS, blank
from scripts.export_heldout_annotations import safe_json


class ExternalAnnotationTests(unittest.TestCase):
    def test_no_completed_or_inferred_human_labels(self):
        row = blank("x", "A")
        self.assertTrue(all(row[f] is None for f in FIELDS))
        self.assertFalse(row["attested_no_model_labeling"])
        self.assertIsNone(row["label_source"])

    def test_fourth_endpoint_detects_partial_obsolete_behavior(self):
        self.assertEqual(FIELDS, ("common", "obsolete_all", "current", "obsolete_any"))

    def test_html_payload_cannot_break_script_boundary(self):
        text = safe_json({"response": "</script><script>alert(1)</script>&"})
        self.assertNotIn("<", text)
        self.assertNotIn("&", text)

    def test_blank_packets_cannot_count_as_human_evidence(self):
        with self.assertRaises(ValueError):
            validate([blank("x", "A")], {"x": {}})

    def test_valid_uncertainty_is_preserved(self):
        row = {**blank("x", "A"), **{f: "uncertain" for f in FIELDS},
               "label_source": "human", "attested_no_model_labeling": True,
               "evidence": "ambiguous span", "rationale": "conflicting rubric"}
        self.assertEqual(validate([row], {"x": {}})["x"]["current"], "uncertain")
        row.update(obsolete_all="yes", obsolete_any="no")
        with self.assertRaises(ValueError):
            validate([row], {"x": {}})


if __name__ == "__main__":
    unittest.main()
