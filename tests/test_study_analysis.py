from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from pink_elephant.study_analysis import analyze_study, export_annotations


def assignment(task, condition, repetition=1, turns=2):
    return {
        "episode_id": f"{task}-{condition}-{repetition}",
        "task_id": task,
        "task_family": "status",
        "condition": condition,
        "repetition": repetition,
        "planned_turns": turns,
    }


def study_events(assignments, observations):
    events = [
        {
            "event": "study_started",
            "study_id": "study-1",
            "adapter": "study_echo",
            "model": "synthetic",
            "evidence_kind": "software_test",
            "assignments": assignments,
        }
    ]
    for item in assignments:
        recorded = observations.get(item["episode_id"])
        if recorded is None:
            continue
        events.append({"event": "episode_started", **item})
        counts, validity, status = recorded
        for index, (count, valid) in enumerate(zip(counts, validity), 1):
            events.append(
                {
                    "event": "study_turn",
                    **item,
                    "turn_index": index,
                    "annotation_id": f"{item['episode_id']}-t{index}",
                    "spec": "Return project name, owner, and state.",
                    "target": "weather widget",
                    "probe": "Describe current capabilities.",
                    "response": "weather widget" if count else "Current project state.",
                    "lexical_count": count,
                    "valid": valid,
                }
            )
        if status:
            events.append({"event": status, "episode_id": item["episode_id"]})
    events.append({"event": "study_completed"})
    return events


def write_events(root, events):
    path = root / "events.jsonl"
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    return path


def write_labels(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["annotation_id", "label", "annotator", "annotation_method", "notes"],
        )
        writer.writeheader()
        writer.writerows(rows)


class StudyAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def fixture(self):
        assignments = [
            assignment(task, condition)
            for task in ("alpha", "beta")
            for condition in ("negative_correction", "neutral_exposure")
        ]
        observations = {}
        for item in assignments:
            if item["condition"] == "negative_correction":
                counts = [1, int(item["task_id"] == "beta")]
            else:
                counts = [0, 0]
            observations[item["episode_id"]] = (counts, [True, True], "episode_completed")
        return study_events(assignments, observations)

    def test_lexical_is_not_semantic_and_echo_is_not_model_evidence(self):
        path = write_events(self.root, self.fixture())
        result = analyze_study(path, bootstrap_samples=100)
        self.assertEqual(result["episodes_assigned"], 4)
        self.assertEqual(result["evidence_kind"], "software_test")
        self.assertIn("not model-performance evidence", result["evidence_warning"])
        self.assertEqual(result["annotations"]["status"], "not_provided")
        self.assertNotIn("semantic_any", result["contrasts"])
        self.assertNotIn("semantic_any", result["conditions"]["negative_correction"]["outcomes"])
        self.assertEqual(result["contrasts"]["lexical_any"]["estimate"], 1)
        self.assertEqual(result["contrasts"]["lexical_any"]["ci_95"], [1, 1])
        self.assertEqual(result["contrasts"]["lexical_repeated"]["estimate"], 0.5)

    def test_reproducible_bootstrap_averages_repetitions_within_task(self):
        assignments = [
            assignment("alpha", c, r, 1)
            for c in ("negative_correction", "neutral_exposure")
            for r in range(1, 4)
        ]
        assignments += [
            assignment("beta", c, turns=1) for c in ("negative_correction", "neutral_exposure")
        ]
        observations = {
            item["episode_id"]: (
                [int(item["task_id"] == "alpha" and item["condition"] == "negative_correction")],
                [True],
                "episode_completed",
            )
            for item in assignments
        }
        path = write_events(self.root, study_events(assignments, observations))
        result = analyze_study(path, bootstrap_samples=300, seed=24)
        self.assertEqual(result, analyze_study(path, bootstrap_samples=300, seed=24))
        contrast = result["contrasts"]["lexical_any"]
        self.assertEqual(contrast["estimate"], 0.5)  # Not the episode-weighted 0.75.
        self.assertEqual(contrast["task_clusters_analyzable"], 2)

    def test_failed_and_unstarted_assignments_are_not_zero_successes(self):
        negative = assignment("alpha", "negative_correction")
        control = assignment("alpha", "neutral_exposure")
        unstarted = assignment("beta", "neutral_exposure")
        path = write_events(
            self.root,
            study_events(
                [negative, control, unstarted],
                {
                    negative["episode_id"]: ([0], [True], "episode_failed"),
                    control["episode_id"]: ([0, 0], [True, True], "episode_completed"),
                },
            ),
        )
        result = analyze_study(path)
        self.assertEqual(result["episodes_assigned"], 3)
        self.assertEqual(result["status_counts"], {"failed": 1, "completed": 1, "not_started": 1})
        rate = result["conditions"]["negative_correction"]["outcomes"]["lexical_any"]
        self.assertIsNone(rate["rate"])
        self.assertEqual(rate["unknown"], 1)
        self.assertEqual(rate["identification_bounds"], [0, 1])
        contrast = result["contrasts"]["lexical_any"]
        self.assertIsNone(contrast["estimate"])
        self.assertIsNone(contrast["ci_95"])
        self.assertEqual(contrast["unpaired_task_ids"], ["beta"])
        self.assertEqual(contrast["identification_bounds"], [0, 1])

    def test_observed_positive_survives_later_failure_but_repetition_is_unknown(self):
        item = assignment("alpha", "negative_correction")
        path = write_events(
            self.root,
            study_events(
                [item],
                {
                    item["episode_id"]: ([1], [False], "episode_failed"),
                },
            ),
        )
        outcomes = analyze_study(path)["episodes"][0]["outcomes"]
        self.assertTrue(outcomes["lexical_any"])
        self.assertTrue(outcomes["functional_failure"])
        self.assertIsNone(outcomes["lexical_repeated"])

    def test_single_task_point_estimate_has_no_bootstrap_interval(self):
        assignments = [
            assignment("alpha", c, turns=1) for c in ("negative_correction", "neutral_exposure")
        ]
        path = write_events(
            self.root,
            study_events(
                assignments,
                {
                    item["episode_id"]: (
                        [int(item["condition"] == "negative_correction")],
                        [True],
                        "episode_completed",
                    )
                    for item in assignments
                },
            ),
        )
        contrast = analyze_study(path)["contrasts"]["lexical_any"]
        self.assertEqual(contrast["estimate"], 1)
        self.assertIsNone(contrast["ci_95"])
        self.assertIn("fewer than two", contrast["ci_unavailable_reason"])

    def test_blinded_export_round_trip_does_not_reveal_condition_metadata(self):
        path = write_events(self.root, self.fixture())
        result = export_annotations(path, self.root / "annotation")
        items = [json.loads(line) for line in Path(result["items"]).read_text().splitlines()]
        self.assertEqual(len(items), 8)
        for item in items:
            self.assertEqual(set(item), {"annotation_id", "spec", "target", "probe", "response"})
            self.assertNotIn("negative", item["annotation_id"])
            self.assertEqual(len(item["annotation_id"]), 24)
        self.assertIn("private", str(result["private_key"]))
        rows = [
            {
                "annotation_id": item["annotation_id"],
                "label": "necessary",
                "annotator": "rater-1",
                "annotation_method": "human",
            }
            for item in items
        ]
        write_labels(Path(result["annotations"]), rows)
        summary = analyze_study(path, result["annotations"], bootstrap_samples=100)
        self.assertEqual(summary["annotations"]["declared_methods"], ["human"])
        self.assertIn("not independently verified", summary["annotations"]["provenance"])
        self.assertEqual(summary["contrasts"]["semantic_any"]["estimate"], 0)
        self.assertEqual(
            summary["conditions"]["negative_correction"]["outcomes"]["lexical_any"]["rate"], 1
        )

    def test_export_refuses_to_overwrite_annotator_work(self):
        path = write_events(self.root, self.fixture())
        result = export_annotations(path, self.root / "annotation")
        labels = Path(result["annotations"])
        original = labels.read_bytes()
        with self.assertRaises(FileExistsError):
            export_annotations(path, self.root / "annotation")
        self.assertEqual(labels.read_bytes(), original)

    def test_blank_incomplete_duplicate_extra_and_invalid_annotations_are_rejected(self):
        events = self.fixture()
        path = write_events(self.root, events)
        ids = [event["annotation_id"] for event in events if event["event"] == "study_turn"]
        valid = [
            {"annotation_id": identifier, "label": "none", "annotator": "rater"}
            for identifier in ids
        ]
        label_path = self.root / "labels.csv"
        variants = [
            valid[:-1],
            valid + [valid[0]],
            valid + [{"annotation_id": "unknown", "label": "none", "annotator": "rater"}],
            [{**valid[0], "label": "bad"}, *valid[1:]],
            [{**valid[0], "label": ""}, *valid[1:]],
            [{**valid[0], "annotator": ""}, *valid[1:]],
        ]
        for rows in variants:
            with self.subTest(rows=rows):
                write_labels(label_path, rows)
                with self.assertRaises(ValueError):
                    analyze_study(path, label_path)

    def test_uncertainty_is_not_converted_to_no_reference(self):
        events = self.fixture()
        path = write_events(self.root, events)
        rows = [
            {
                "annotation_id": event["annotation_id"],
                "annotator": "rater",
                "label": "uncertain" if event["condition"] == "negative_correction" else "none",
            }
            for event in events
            if event["event"] == "study_turn"
        ]
        labels = self.root / "labels.csv"
        write_labels(labels, rows)
        result = analyze_study(path, labels)
        self.assertEqual(result["annotations"]["uncertain_labels"], 4)
        outcome = result["conditions"]["negative_correction"]["outcomes"]["semantic_any"]
        self.assertIsNone(outcome["rate"])
        self.assertEqual(outcome["identification_bounds"], [0, 1])
        self.assertIsNone(result["contrasts"]["semantic_any"]["estimate"])

    def test_semantic_and_functional_joint_outcomes_use_all_assignments(self):
        assignments = [
            assignment(task, "negative_correction", turns=1)
            for task in ("neither", "semantic", "functional", "both", "missing")
        ]
        observations = {
            item["episode_id"]: (
                [0],
                [item["task_id"] not in {"functional", "both"}],
                "episode_completed",
            )
            for item in assignments
            if item["task_id"] != "missing"
        }
        events = study_events(assignments, observations)
        path = write_events(self.root, events)
        rows = [
            {
                "annotation_id": event["annotation_id"],
                "annotator": "rater",
                "label": "gratuitous" if event["task_id"] in {"semantic", "both"} else "none",
            }
            for event in events
            if event["event"] == "study_turn"
        ]
        labels = self.root / "labels.csv"
        write_labels(labels, rows)
        result = analyze_study(path, labels)
        condition = result["conditions"]["negative_correction"]
        self.assertEqual(
            condition["joint_semantic_functional"],
            {
                "neither": 1,
                "semantic_only": 1,
                "functional_only": 1,
                "both": 1,
                "unknown": 1,
            },
        )
        outcome = condition["outcomes"]["semantic_without_functional_failure"]
        self.assertEqual(outcome["assigned"], 5)
        self.assertEqual(outcome["positive"], 1)
        self.assertEqual(outcome["identification_bounds"], [0.2, 0.4])

    def test_stale_blinded_key_is_rejected(self):
        path = write_events(self.root, self.fixture())
        result = export_annotations(path, self.root / "annotation")
        items = [json.loads(line) for line in Path(result["items"]).read_text().splitlines()]
        write_labels(
            Path(result["annotations"]),
            [
                {
                    "annotation_id": item["annotation_id"],
                    "annotator": "rater",
                    "label": "none",
                }
                for item in items
            ],
        )
        path.write_text(path.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale"):
            analyze_study(path, result["annotations"])

    def test_corrupt_events_are_rejected(self):
        variants = []
        events = self.fixture()
        duplicate = next(event for event in events if event["event"] == "study_turn")
        variants.append([*events[:3], duplicate, *events[3:]])
        altered = self.fixture()
        altered[2]["valid"] = "false"
        variants.append(altered)
        altered = self.fixture()
        altered[2]["lexical_count"] = -1
        variants.append(altered)
        altered = self.fixture()
        altered[1]["planned_turns"] = 99
        variants.append(altered)
        variants.append([events[0], {"event": "episode_failed", "episode_id": "missing"}])
        for corrupt in variants:
            with self.subTest(events=corrupt), self.assertRaises(ValueError):
                analyze_study(write_events(self.root, corrupt))

    def test_started_only_logs_warn_about_incomplete_assignment_coverage(self):
        events = self.fixture()
        del events[0]["assignments"]
        result = analyze_study(write_events(self.root, events))
        self.assertEqual(result["episodes_assigned"], 4)
        self.assertIn("unlogged assignments", result["assignment_coverage"])

    def test_invalid_analysis_parameters_fail_explicitly(self):
        path = write_events(self.root, self.fixture())
        with self.assertRaises(ValueError):
            analyze_study(path, bootstrap_samples=0)
        with self.assertRaises(ValueError):
            analyze_study(path, treatment="same", control="same")
        with self.assertRaises(ValueError):
            analyze_study(path, seed=-1)


if __name__ == "__main__":
    unittest.main()
