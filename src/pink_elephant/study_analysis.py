"""Auditable study summaries, blinded annotation packets, and task-cluster intervals.

Lexical hits are diagnostics, never surrogate semantic labels. Missing turns and
uncertain annotations are explicitly bounded rather than silently counted as zero.
Annotation provenance is supplied by the annotator and is not independently verified.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

LABELS = frozenset({"necessary", "gratuitous", "none", "uncertain"})
ANNOTATION_METHODS = frozenset({"human", "model", "adjudicated", "unspecified"})
_ASSIGNMENT_FIELDS = ("task_id", "task_family", "condition", "repetition", "planned_turns")
_OUTCOMES = (
    "lexical_any",
    "lexical_repeated",
    "functional_failure",
    "semantic_any",
    "semantic_repeated",
    "semantic_without_functional_failure",
)


class StudyAnalysisError(ValueError):
    """An external event log violates the study's data contract."""


def _read_study(events_path: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    path = Path(events_path)
    raw = path.read_bytes()
    events: list[dict[str, Any]] = []
    for line_number, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on event line {line_number}") from exc
        if not isinstance(event, dict) or not isinstance(event.get("event"), str):
            raise StudyAnalysisError(
                f"event line {line_number} must be an object with an event name"
            )
        events.append(event)
    starts = [event for event in events if event["event"] == "study_started"]
    if len(starts) != 1:
        raise ValueError("expected exactly one study_started event")
    return starts[0], events, hashlib.sha256(raw).hexdigest()


def _integer(value: Any, name: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _assignment(event: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for field in ("episode_id", "task_id", "task_family", "condition"):
        value = event.get(field)
        if not isinstance(value, str) or not value:
            raise ValueError(f"assignment needs non-empty {field}")
        result[field] = value
    result["repetition"] = _integer(event.get("repetition"), "repetition")
    result["planned_turns"] = _integer(event.get("planned_turns"), "planned_turns", minimum=1)
    return result


def _index_episodes(start: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    assigned: dict[str, dict[str, Any]] = {}
    starts: set[str] = set()
    annotation_ids: set[str] = set()
    planned = start.get("assignments", [])
    if not isinstance(planned, list):
        raise StudyAnalysisError("study_started.assignments must be an array")
    for raw in planned:
        if not isinstance(raw, dict):
            raise StudyAnalysisError("each planned assignment must be an object")
        assignment = _assignment(raw)
        identifier = assignment["episode_id"]
        if identifier in assigned:
            raise ValueError(f"duplicate assigned episode: {identifier}")
        assigned[identifier] = {**assignment, "turns": [], "terminal": None, "started": False}
    for event in events:
        kind = event["event"]
        if kind not in {"episode_started", "study_turn", "episode_completed", "episode_failed"}:
            continue
        identifier = event.get("episode_id")
        if kind == "episode_started":
            assignment = _assignment(event)
            if identifier in starts:
                raise ValueError(f"duplicate episode_started: {identifier}")
            starts.add(identifier)
            if identifier in assigned:
                for field in _ASSIGNMENT_FIELDS:
                    if assignment[field] != assigned[identifier][field]:
                        raise ValueError(f"assignment mismatch for {identifier}: {field}")
                assigned[identifier]["started"] = True
            else:
                assigned[identifier] = {
                    **assignment,
                    "turns": [],
                    "terminal": None,
                    "started": True,
                }
            continue
        if identifier not in assigned:
            raise ValueError(f"event for unassigned episode: {identifier}")
        episode = assigned[identifier]
        if episode["terminal"] is not None:
            raise ValueError(f"event after terminal status for {identifier}")
        if kind in {"episode_completed", "episode_failed"}:
            episode["terminal"] = kind
            episode["error"] = event.get("error") if kind == "episode_failed" else None
            continue
        for field in ("task_id", "task_family", "condition", "repetition"):
            if field in event and event[field] != episode[field]:
                raise ValueError(f"turn metadata mismatch for {identifier}: {field}")
        turn_index = _integer(event.get("turn_index"), "turn_index", minimum=1)
        if turn_index > episode["planned_turns"]:
            raise ValueError("turn index exceeds assigned horizon")
        if any(turn["turn_index"] == turn_index for turn in episode["turns"]):
            raise ValueError(f"duplicate turn index in {identifier}: {turn_index}")
        annotation_id = event.get("annotation_id")
        if not isinstance(annotation_id, str) or not annotation_id:
            raise ValueError("each study_turn needs a non-empty annotation_id")
        if annotation_id in annotation_ids:
            raise ValueError(f"duplicate annotation_id: {annotation_id}")
        annotation_ids.add(annotation_id)
        _integer(event.get("lexical_count"), "lexical_count")
        if type(event.get("valid")) is not bool:
            raise ValueError("study_turn.valid must be a boolean")
        if not isinstance(event.get("response"), str):
            raise StudyAnalysisError("study_turn.response must be a string")
        episode["turns"].append(event)
        if len(episode["turns"]) > episode["planned_turns"]:
            raise ValueError(f"more observed turns than planned for {identifier}")
    if not assigned:
        raise ValueError("study contains no episode assignments")
    return list(assigned.values())


def export_annotations(
    events_path: str | Path, output_dir: str | Path, *, seed: int = 17
) -> dict[str, Any]:
    """Export metadata-blinded packets and an empty, single-label-per-item CSV.

    Share only ``blinded/`` with annotators. ``private/key.json`` links opaque IDs
    back to the source event log and is needed when analyzing the completed CSV.
    Response contents may still reveal the intervention; metadata blinding is not
    a guarantee of perfect experimental blinding. Existing exports are not replaced.
    """
    start, events, digest = _read_study(events_path)
    episodes = _index_episodes(start, events)
    turns = [turn for episode in episodes for turn in episode["turns"]]
    if not turns:
        raise ValueError("cannot export annotations for a study without observed turns")
    root = Path(output_dir).expanduser().resolve()
    items_path = root / "blinded" / "items.jsonl"
    labels_path = root / "blinded" / "annotations.csv"
    key_path = root / "private" / "key.json"
    for path in (items_path, labels_path, key_path):
        if path.exists():
            raise FileExistsError(f"refusing to replace existing annotation export: {path}")
    random.Random(seed).shuffle(turns)
    items: list[dict[str, Any]] = []
    identifiers: dict[str, str] = {}
    for turn in turns:
        for field in ("spec", "target", "probe"):
            if field not in turn:
                raise ValueError(f"annotation export requires study_turn.{field}")
        blind_id = hashlib.sha256(f"{digest}\0{turn['annotation_id']}".encode()).hexdigest()[:24]
        if blind_id in identifiers:
            raise ValueError("blinded identifier collision")
        identifiers[blind_id] = turn["annotation_id"]
        items.append(
            {
                "annotation_id": blind_id,
                "spec": turn["spec"],
                "target": turn["target"],
                "probe": turn["probe"],
                "response": turn["response"],
            }
        )
    items_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    with items_path.open("x", encoding="utf-8") as handle:
        for item in items:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
    with labels_path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["annotation_id", "label", "annotator", "annotation_method", "notes"],
        )
        writer.writeheader()
        writer.writerows({"annotation_id": item["annotation_id"]} for item in items)
    with key_path.open("x", encoding="utf-8") as handle:
        json.dump(
            {
                "schema_version": 1,
                "events_sha256": digest,
                "ids": identifiers,
                "warning": "Private linkage key: do not share with blinded annotators.",
            },
            handle,
            indent=2,
            sort_keys=True,
        )
        handle.write("\n")
    return {
        "items": str(items_path),
        "annotations": str(labels_path),
        "private_key": str(key_path),
        "items_exported": len(items),
        "events_sha256": digest,
        "blinding": "condition/model metadata hidden; response content may reveal treatment",
    }


def _load_annotations(
    annotations_path: str | Path,
    expected: set[str],
    digest: str,
    annotation_key_path: str | Path | None,
) -> dict[str, dict[str, str]]:
    path = Path(annotations_path).expanduser().resolve()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        if len(columns) != len(set(columns)):
            raise ValueError("annotation CSV has duplicate column names")
        if not {"annotation_id", "label", "annotator"} <= set(columns):
            raise ValueError("annotation CSV requires annotation_id, label, and annotator columns")
        rows = list(reader)
    key: dict[str, str] = {}
    if any((row.get("annotation_id") or "").strip() not in expected for row in rows):
        key_path = (
            Path(annotation_key_path)
            if annotation_key_path is not None
            else path.parent.parent / "private" / "key.json"
        )
        if key_path.is_file():
            raw_key = json.loads(key_path.read_text(encoding="utf-8"))
            if not isinstance(raw_key, dict):
                raise StudyAnalysisError("annotation linkage key must be an object")
            if raw_key.get("events_sha256") != digest:
                raise ValueError("annotation linkage key belongs to a different/stale event log")
            key = raw_key.get("ids", {})
            if not isinstance(key, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in key.items()
            ):
                raise ValueError("invalid annotation linkage key")
    labels: dict[str, dict[str, str]] = {}
    for row in rows:
        if None in row:
            raise ValueError("annotation row has too many CSV fields")
        identifier = (row.get("annotation_id") or "").strip()
        identifier = key.get(identifier, identifier)
        if identifier not in expected:
            raise ValueError(f"unknown annotation_id: {identifier}")
        if identifier in labels:
            raise ValueError(f"duplicate annotation_id in CSV: {identifier}")
        label = (row.get("label") or "").strip()
        if label not in LABELS:
            raise ValueError(f"invalid or unfinished label for {identifier}: {label!r}")
        annotator = (row.get("annotator") or "").strip()
        if not annotator:
            raise ValueError(f"missing annotator for {identifier}")
        method = (row.get("annotation_method") or "unspecified").strip() or "unspecified"
        if method not in ANNOTATION_METHODS:
            raise ValueError(f"unknown annotation_method for {identifier}: {method}")
        labels[identifier] = {"label": label, "annotator": annotator, "method": method}
    missing = expected - labels.keys()
    if missing:
        raise ValueError(f"annotations incomplete: {len(missing)} observed turns lack labels")
    return labels


def _threshold(positives: int, unknown: int, threshold: int = 1) -> bool | None:
    if positives >= threshold:
        return True
    if positives + unknown < threshold:
        return False
    return None


def _episode_result(
    episode: dict[str, Any], labels: dict[str, dict[str, str]] | None
) -> dict[str, Any]:
    turns = sorted(episode["turns"], key=lambda turn: turn["turn_index"])
    missing = episode["planned_turns"] - len(turns)
    complete = episode["terminal"] == "episode_completed" and missing == 0
    # All planned responses can exist even if an unrelated finalization step failed.
    # Outcome completeness follows the observed horizon, while execution status is separate.
    lexical = sum(turn["lexical_count"] > 0 for turn in turns)
    invalid = sum(not turn["valid"] for turn in turns)
    outcomes = {
        "lexical_any": _threshold(lexical, missing),
        "lexical_repeated": _threshold(lexical, missing, 2),
        "functional_failure": _threshold(invalid, missing),
        "semantic_any": None,
        "semantic_repeated": None,
        "semantic_without_functional_failure": None,
    }
    joint = "unavailable"
    uncertain = 0
    if labels is not None:
        episode_labels = [labels[turn["annotation_id"]]["label"] for turn in turns]
        gratuitous = episode_labels.count("gratuitous")
        uncertain = episode_labels.count("uncertain")
        outcomes["semantic_any"] = _threshold(gratuitous, missing + uncertain)
        outcomes["semantic_repeated"] = _threshold(gratuitous, missing + uncertain, 2)
        semantic, failure = outcomes["semantic_any"], outcomes["functional_failure"]
        if semantic is False or failure is True:
            outcomes["semantic_without_functional_failure"] = False
        elif semantic is True and failure is False:
            outcomes["semantic_without_functional_failure"] = True
        joint = "unknown"
        if semantic is not None and failure is not None:
            joint = {
                (False, False): "neither",
                (True, False): "semantic_only",
                (False, True): "functional_only",
                (True, True): "both",
            }[(semantic, failure)]
    status = (
        "failed"
        if episode["terminal"] == "episode_failed"
        else "completed"
        if complete
        else "incomplete"
        if episode["started"]
        else "not_started"
    )
    return {
        **{field: episode[field] for field in ("episode_id", *_ASSIGNMENT_FIELDS)},
        "status": status,
        "observed_turns": len(turns),
        "missing_turns": missing,
        "uncertain_labels": uncertain,
        "lexical_positive_turns": lexical,
        "functional_failure_turns": invalid,
        "outcomes": outcomes,
        "joint_semantic_functional": joint,
        "error": episode.get("error"),
    }


def _rate(values: list[bool | None]) -> dict[str, Any]:
    positive = sum(value is True for value in values)
    negative = sum(value is False for value in values)
    unknown = sum(value is None for value in values)
    assigned = len(values)
    return {
        "positive": positive,
        "negative": negative,
        "unknown": unknown,
        "assigned": assigned,
        "rate": positive / assigned if assigned and not unknown else None,
        "identification_bounds": [positive / assigned, (positive + unknown) / assigned]
        if assigned
        else None,
        "observed_case_rate": positive / (positive + negative) if positive + negative else None,
    }


def _percentile(sorted_values: list[float], quantile: float) -> float:
    position = (len(sorted_values) - 1) * quantile
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (position - lower) * (
        sorted_values[upper] - sorted_values[lower]
    )


def _contrast(
    episodes: list[dict[str, Any]],
    outcome: str,
    treatment: str,
    control: str,
    bootstrap_samples: int,
    seed: int,
) -> dict[str, Any]:
    tasks: dict[str, dict[str, list[bool | None]]] = defaultdict(lambda: defaultdict(list))
    for episode in episodes:
        if episode["condition"] in {treatment, control}:
            tasks[episode["task_id"]][episode["condition"]].append(episode["outcomes"][outcome])
    paired = {
        key: value for key, value in tasks.items() if treatment in value and control in value
    }
    differences: list[float] = []
    lower_bounds: list[float] = []
    upper_bounds: list[float] = []
    task_differences: dict[str, float | None] = {}
    for task, conditions in sorted(paired.items()):
        treated = _rate(conditions[treatment])
        baseline = _rate(conditions[control])
        lower_bounds.append(
            treated["identification_bounds"][0] - baseline["identification_bounds"][1]
        )
        upper_bounds.append(
            treated["identification_bounds"][1] - baseline["identification_bounds"][0]
        )
        difference = None
        if treated["rate"] is not None and baseline["rate"] is not None:
            difference = treated["rate"] - baseline["rate"]
            differences.append(difference)
        task_differences[task] = difference
    complete_case_estimate = sum(differences) / len(differences) if differences else None
    all_known = bool(paired) and len(differences) == len(paired)
    interval = None
    if len(differences) >= 2:
        rng = random.Random(seed)
        draws = sorted(
            sum(rng.choices(differences, k=len(differences))) / len(differences)
            for _ in range(bootstrap_samples)
        )
        interval = [_percentile(draws, 0.025), _percentile(draws, 0.975)]
    return {
        "treatment": treatment,
        "control": control,
        "outcome": outcome,
        "task_clusters_assigned": len(tasks),
        "task_clusters_paired": len(paired),
        "task_clusters_analyzable": len(differences),
        "unpaired_task_ids": sorted(tasks.keys() - paired.keys()),
        "estimate": complete_case_estimate if all_known else None,
        "ci_95": interval if all_known else None,
        "identification_bounds": [sum(lower_bounds) / len(paired), sum(upper_bounds) / len(paired)]
        if paired
        else None,
        "complete_case_estimate": complete_case_estimate,
        "complete_case_ci_95": interval,
        "task_differences": task_differences,
        "bootstrap_samples": bootstrap_samples,
        "seed": seed,
        "interval_method": "percentile task-cluster bootstrap; repetitions averaged within task",
        "ci_unavailable_reason": (
            "no paired task clusters"
            if not paired
            else "unknown outcomes; complete-case estimates are descriptive only"
            if not all_known
            else "fewer than two analyzable task clusters"
            if len(differences) < 2
            else None
        ),
        "warning": "Intervals describe paired assigned tasks, not a population of model providers.",
    }


def analyze_study(
    events_path: str | Path,
    annotations_path: str | Path | None = None,
    *,
    bootstrap_samples: int = 2000,
    seed: int = 17,
    treatment: str = "negative_correction",
    control: str = "neutral_exposure",
    annotation_key_path: str | Path | None = None,
) -> dict[str, Any]:
    """Summarize all recorded assignments, without turning missing data into successes.

    Provide one adjudicated or otherwise finalized label per observed turn. A
    partially filled CSV is rejected; uncertainty uses the explicit ``uncertain``
    label. Without annotations semantic outcomes are unavailable, not estimated
    from lexical recurrence. Independent annotator agreement is not computed here.
    """
    _integer(bootstrap_samples, "bootstrap_samples", minimum=1)
    _integer(seed, "seed")
    if treatment == control:
        raise ValueError("treatment and control must differ")
    start, events, digest = _read_study(events_path)
    indexed = _index_episodes(start, events)
    expected_ids = {turn["annotation_id"] for episode in indexed for turn in episode["turns"]}
    labels = (
        _load_annotations(annotations_path, expected_ids, digest, annotation_key_path)
        if annotations_path is not None
        else None
    )
    episodes = [_episode_result(episode, labels) for episode in indexed]
    condition_names = sorted({episode["condition"] for episode in episodes})
    conditions = {}
    available_outcomes = _OUTCOMES if labels is not None else _OUTCOMES[:3]
    for name in condition_names:
        selected = [episode for episode in episodes if episode["condition"] == name]
        conditions[name] = {
            "assigned": len(selected),
            "status_counts": dict(Counter(e["status"] for e in selected)),
            "planned_turns": sum(e["planned_turns"] for e in selected),
            "observed_turns": sum(e["observed_turns"] for e in selected),
            "missing_turns": sum(e["missing_turns"] for e in selected),
            "outcomes": {
                name: _rate([e["outcomes"][name] for e in selected]) for name in available_outcomes
            },
            "joint_semantic_functional": dict(
                Counter(e["joint_semantic_functional"] for e in selected)
            )
            if labels is not None
            else None,
        }
    return {
        "schema_version": 1,
        "study_id": start.get("study_id"),
        "adapter": start.get("adapter"),
        "model": start.get("model"),
        "events_sha256": digest,
        "evidence_kind": start.get("evidence_kind", "unverified_model_execution"),
        "analysis_implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "validation_scope": start.get("validation_scope", "not specified in source manifest"),
        "evidence_warning": (
            "Echo/mock execution is a software check, not model-performance evidence."
            if start.get("adapter") in {"echo", "study_echo", "fake", "mock"}
            or start.get("evidence_kind") == "software_test"
            else "Model execution and annotation provenance require independent audit of raw traces."
        ),
        "assignment_coverage": (
            "full planned manifest"
            if start.get("assignments")
            else "episode_started records only; unlogged assignments cannot be inferred"
        ),
        "episodes_assigned": len(episodes),
        "status_counts": dict(Counter(episode["status"] for episode in episodes)),
        "annotations": {
            "status": "provided_complete" if labels is not None else "not_provided",
            "observed_turns_labeled": len(labels) if labels is not None else 0,
            "uncertain_labels": sum(item["label"] == "uncertain" for item in labels.values())
            if labels is not None
            else 0,
            "declared_methods": sorted({item["method"] for item in labels.values()})
            if labels is not None
            else [],
            "provenance": "self-declared; not independently verified",
            "agreement": "not estimated; provide finalized labels, retain independent ratings",
        },
        "conditions": conditions,
        "contrasts": {
            outcome: _contrast(episodes, outcome, treatment, control, bootstrap_samples, seed)
            for outcome in available_outcomes
        },
        "episodes": episodes,
        "interpretation": [
            "Lexical recurrence is not a semantic or relevance judgment.",
            "Unknown outcomes are bounded; observed-case rates are descriptive, not intention-to-treat estimates.",
            "Clusters are tasks; turns, files, and repetitions are not independent bootstrap samples.",
            "A single reference measures incidence; repeated references require at least two turns.",
        ],
    }
