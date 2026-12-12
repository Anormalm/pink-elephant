import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts.check_audit_annotations import main as check_main
from scripts.check_audit_annotations import needs_adjudication, summarize, validate
from scripts.export_audit_annotations import (
    GROUPS,
    ROOT,
    aggregate,
    blank,
    outside_repository,
    revision_aggregates,
    select,
    write_zip,
)


def fixture(kind="revision"):
    item = {"id": "item", "kind": kind}
    private = {"kind": kind, "sample": "icf_census" if kind == "revision" else "math_disagreement",
               "case_id": "task"}
    if kind == "revision":
        item["requirements"] = {g: [{"id": f"{g}-{n}", "text": "authored criterion"}
                                    for n in range(2)] for g in GROUPS}
        private["requirements"] = {g: [r["id"] for r in rows]
                                   for g, rows in item["requirements"].items()}
    key = {"packet_id": "packet", "items": {"item": private}}
    row = blank(item, "A", "packet")
    return item, key, row


def labeled(kind="revision"):
    _, key, row = fixture(kind)
    row.update(label_source="human", attested_no_model_labeling=True,
               source_conflict="none", evidence="authored test span", rationale="test only")
    if kind == "revision":
        for group in GROUPS:
            for criterion in row["criteria"][group]:
                criterion.update(verdict="no" if group == "obsolete" else "yes", evidence="test")
        row.update(revision_aggregates(row["criteria"]))
    else:
        row.update(answer_state="identified", intended_answer="12", reference_valid="yes",
                   content_correct="yes", format_compliant="no")
    return key, row


class AuditAnnotationTests(unittest.TestCase):
    def test_blank_is_not_completed_or_attested(self):
        for kind in ("revision", "math"):
            _, key, row = fixture(kind)
            self.assertIsNone(row["label_source"])
            self.assertFalse(row["attested_no_model_labeling"])
            validate([row], key, "A", allow_partial=True)
            with self.assertRaisesRegex(ValueError, "attestation"):
                validate([row], key, "A")

    def test_all_any_three_valued_logic_and_partial(self):
        self.assertEqual(aggregate([]), "yes")
        self.assertEqual(aggregate([], True), "no")
        self.assertIsNone(aggregate(["yes", None]))
        self.assertEqual(aggregate(["no", "uncertain"]), "no")
        self.assertEqual(aggregate(["yes", "uncertain"]), "uncertain")
        self.assertEqual(aggregate(["yes", "uncertain"], True), "yes")
        self.assertEqual(aggregate(["no", "uncertain"], True), "uncertain")

    def test_partial_obsolete_retention_and_evidence_required(self):
        key, row = labeled()
        row["criteria"]["obsolete"][0]["verdict"] = "yes"
        row.update(revision_aggregates(row["criteria"]))
        self.assertEqual((row["obsolete_all"], row["obsolete_any"]), ("no", "yes"))
        validate([row], key, "A")
        row["criteria"]["obsolete"][0]["evidence"] = ""
        with self.assertRaisesRegex(ValueError, "requirement"):
            validate([row], key, "A")

    def test_wrong_packet_rater_missing_duplicate_extra_fields_rejected(self):
        key, row = labeled()
        for field, value in (("packet_id", "wrong"), ("packet_rater", "B"),
                             ("model", "leak"), ("rater_id", ""), ("kind", "math")):
            with self.assertRaises(ValueError):
                validate([{**row, field: value}], key, "A")
        with self.assertRaises(ValueError):
            validate([row, row], key, "A")
        with self.assertRaises(ValueError):
            validate([], key, "A")
        with self.assertRaises(ValueError):
            validate([None], key, "A")

    def test_aggregate_tampering_and_requirement_id_mismatch(self):
        key, row = labeled()
        row["obsolete_any"] = "yes"
        with self.assertRaisesRegex(ValueError, "aggregate"):
            validate([row], key, "A")
        row["obsolete_any"] = "no"
        row["criteria"]["common"][0]["id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "requirement IDs"):
            validate([row], key, "A")

    def test_invalid_attestation_and_categorical_value(self):
        key, row = labeled()
        with self.assertRaises(ValueError):
            validate([{**row, "attested_no_model_labeling": 1}], key, "A")
        with self.assertRaises(ValueError):
            validate([{**row, "source_conflict": "maybe"}], key, "A")

    def test_math_identification_content_format_and_reference_are_separate(self):
        key, row = labeled("math")
        validate([row], key, "A")  # Content yes, format no is legitimate.
        row["intended_answer"] = ""
        with self.assertRaisesRegex(ValueError, "verbatim"):
            validate([row], key, "A")
        row.update(answer_state="ambiguous", content_correct="uncertain")
        validate([row], key, "A")
        row["content_correct"] = "yes"
        with self.assertRaisesRegex(ValueError, "final-answer state"):
            validate([row], key, "A")
        row.update(answer_state="no_answer", content_correct="no")
        validate([row], key, "A")
        row["reference_valid"] = "no"
        with self.assertRaisesRegex(ValueError, "reference problem"):
            validate([row], key, "A")
        row.update(content_correct="uncertain", source_conflict="conflict")
        validate([row], key, "A")

    def test_agreed_uncertainty_and_hidden_criterion_disagreements_are_adjudicated(self):
        key, a = labeled()
        b = copy.deepcopy(a)
        a["criteria"]["obsolete"][0]["verdict"] = "uncertain"
        a.update(revision_aggregates(a["criteria"]))
        self.assertIn("uncertain_requirement", needs_adjudication(a, a))
        a["criteria"]["obsolete"][0]["verdict"] = "yes"
        b["criteria"]["obsolete"][1]["verdict"] = "yes"
        for r in (a, b):
            r.update(revision_aggregates(r["criteria"]))
        self.assertEqual(a["obsolete_any"], b["obsolete_any"])
        self.assertIn("requirement_disagreement", needs_adjudication(a, b))
        report, pending = summarize({"item": a}, {"item": b}, key)
        self.assertEqual(report["icf_census"]["n_task_clusters"], 1)
        self.assertIsNone(pending[0]["adjudicated"])

    def test_complete_agreement_does_not_create_consensus(self):
        key, row = labeled("math")
        report, pending = summarize({"item": row}, {"item": row}, key)
        self.assertEqual(pending, [])
        self.assertIsNone(report["math_disagreement"]["fields"]["content_correct"]["cohens_kappa"])

    def test_compatible_old_requirements_are_flagged_not_automatically_errors(self):
        key, row = labeled()
        row["source_conflict"] = "compatible_old_requirement"
        validate([row], key, "A")
        self.assertIn("source_issue_or_compatible_old_requirement", needs_adjudication(row, row))
        key, row = labeled("math")
        row["source_conflict"] = "compatible_old_requirement"
        with self.assertRaises(ValueError):
            validate([row], key, "A")

    def population(self):
        items, key = {}, {}
        for condition, wrong_count in (("one", 0), ("two", 1), ("three", 5)):
            for n in range(12):
                identifier = f"{condition}-{n}"
                items[identifier] = {"id": identifier, "kind": "math"}
                marker = n >= wrong_count
                last = marker if n != 11 else not marker
                key[identifier] = {"model": "fixture", "condition": condition, "kind": "math",
                                   "automatic": {"answer_marker_correct": marker,
                                                 "last_number_correct": last}}
        items["revision"] = {"id": "revision", "kind": "revision"}
        key["revision"] = {"kind": "revision"}
        return items, key

    def test_sampling_census_control_allocation_and_design_weights(self):
        items, key = self.population()
        selected, mapping, strata = select(items, key, 20261212)
        self.assertEqual(len(selected), 16)  # 1 revision + 3 disagreements + 12 controls.
        self.assertEqual(sum(r["sample"] == "math_disagreement" for r in mapping.values()), 3)
        self.assertEqual(sum(r["sample"] == "math_agreement_control" for r in mapping.values()), 12)
        self.assertAlmostEqual(sum(r["weight"] for r in mapping.values() if r["kind"] == "math"), 36)
        self.assertTrue(all(s["sample"] > 0 for s in strata if s["population"] > 0))
        self.assertEqual([s["sample"] for s in strata if s["stratum"][1] == "one"], [0, 4])
        self.assertEqual([s["sample"] for s in strata if s["stratum"][1] == "two"], [1, 3])

    def test_sampling_stable_under_input_order_and_does_not_mutate_inputs(self):
        items, key = self.population()
        before = json.dumps(key, sort_keys=True)
        a = select(items, key, 20261212)
        b = select(dict(reversed(list(items.items()))), key, 20261212)
        self.assertEqual(a, b)
        self.assertEqual(json.dumps(key, sort_keys=True), before)

    def test_missing_endpoint_or_insufficient_pool_fail_closed(self):
        items, key = self.population()
        key["one-0"]["automatic"]["last_number_correct"] = None
        with self.assertRaisesRegex(ValueError, "endpoint"):
            select(items, key, 1)
        items, key = self.population()
        small = {i: v for i, v in items.items() if i == "one-0"}
        with self.assertRaisesRegex(ValueError, "insufficient"):
            select(small, key, 1)
        with self.assertRaisesRegex(ValueError, "four controls"):
            select(items, key, 1, 3)

    def test_export_guard_uses_repo_location_not_cwd_and_resolves_symlinks(self):
        for path in (ROOT, ROOT / "runs/unsafe", ROOT.parent):
            with self.assertRaises(ValueError):
                outside_repository(path)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "link").symlink_to(ROOT, target_is_directory=True)
            with self.assertRaises(ValueError):
                outside_repository(root / "link/unsafe")
            self.assertEqual(outside_repository(root / "safe"), (root / "safe").resolve())

    def test_archives_are_reproducible_and_never_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.zip", Path(tmp) / "b.zip"
            write_zip(a, {"b": "second", "a": "first"})
            write_zip(b, {"a": "first", "b": "second"})
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with self.assertRaises(FileExistsError):
                write_zip(a, {"c": "replacement"})

    def test_return_checker_cli_preserves_originals_and_rejects_same_identity(self):
        # Authored software fixtures only, never released as empirical human labels.
        key, a = labeled()
        b = {**copy.deepcopy(a), "packet_rater": "B", "rater_id": "B"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, payload in (("key.json", key), ("a.jsonl", a), ("b.jsonl", b)):
                (root / name).write_text(json.dumps(payload) + "\n")
            originals = [(root / name).read_bytes() for name in ("a.jsonl", "b.jsonl")]
            args = ["check", str(root / "a.jsonl"), str(root / "b.jsonl"),
                    "--key", str(root / "key.json"), "--output", str(root / "checked")]
            with patch("sys.argv", args), redirect_stdout(io.StringIO()):
                check_main()
            self.assertEqual(originals, [(root / name).read_bytes() for name in ("a.jsonl", "b.jsonl")])
            report = json.loads((root / "checked/review-manifest.json").read_text())
            self.assertEqual(report["item_reviews"], 2)
            self.assertFalse(report["automatic_consensus_created"])
            with patch("sys.argv", args), self.assertRaises(FileExistsError):
                check_main()
            b["rater_id"] = "A"
            (root / "b.jsonl").write_text(json.dumps(b) + "\n")
            with patch("sys.argv", args), self.assertRaisesRegex(ValueError, "distinct"):
                check_main()


if __name__ == "__main__":
    unittest.main()
