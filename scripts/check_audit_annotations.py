"""Validate both independent audit files; export agreement and blank adjudication.

Never adjudicate automatically, infer human labels, or pool the weighted math sample
as an unweighted population estimate. Raw inputs remain unchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.check_human_annotations import agreement
from scripts.export_audit_annotations import (
    GROUPS,
    MATH_FIELDS,
    REVISION_FIELDS,
    blank,
    outside_repository,
    revision_aggregates,
    sha,
)

VERDICTS = ("yes", "no", "uncertain")


def validate(records, key, packet_rater, allow_partial=False):
    items = key["items"]
    if (not records or any(not isinstance(r, dict) for r in records)
            or len(records) != len(items)
            or any(not isinstance(r.get("id"), str) for r in records)
            or {r["id"] for r in records} != set(items)):
        raise ValueError("missing, duplicate or unexpected item IDs")
    raters = [r.get("rater_id") for r in records]
    if any(not isinstance(r, str) or not r.strip() for r in raters) or len(set(raters)) != 1:
        raise ValueError("one nonempty rater code required")
    for row in records:
        item = items[row["id"]]
        spec = {"id": row["id"], "kind": item["kind"]}
        if item["kind"] == "revision":
            spec["requirements"] = {g: [{"id": i} for i in item["requirements"][g]] for g in GROUPS}
        template = blank(spec, packet_rater, key["packet_id"])
        if (set(row) != set(template) or row["kind"] != item["kind"]
                or row["packet_id"] != key["packet_id"] or row["packet_rater"] != packet_rater):
            raise ValueError("wrong packet, rater, kind or schema")
        if (row["label_source"] not in (None, "human")
                or not isinstance(row["attested_no_model_labeling"], bool)
                or (row["label_source"] == "human") != row["attested_no_model_labeling"]):
            raise ValueError("inconsistent human attestation")
        if not allow_partial and row["label_source"] != "human":
            raise ValueError("human/no-model-labeling attestation required")
        for field in ("evidence", "rationale"):
            if not isinstance(row[field], str) or (not allow_partial and not row[field].strip()):
                raise ValueError("each item needs evidence and rationale")
        issue_values = ("none", "conflict", "uncertain") + (
            ("compatible_old_requirement",) if item["kind"] == "revision" else ())
        if row["source_conflict"] not in ((None,) if allow_partial else ()) + issue_values:
            raise ValueError("missing source conflict judgment")
        if row["kind"] == "revision":
            criteria = row["criteria"]
            if not isinstance(criteria, dict) or set(criteria) != set(GROUPS):
                raise ValueError("wrong requirement groups")
            for group in GROUPS:
                expected = item["requirements"][group]
                actual = criteria[group]
                if (not isinstance(actual, list) or len(actual) != len(expected)
                        or any(not isinstance(r, dict) for r in actual)
                        or [r.get("id") for r in actual] != expected):
                    raise ValueError("wrong or reordered requirement IDs")
                for criterion in actual:
                    if (set(criterion) != {"id", "verdict", "evidence"}
                            or criterion["verdict"] not in ((None,) if allow_partial else ()) + VERDICTS
                            or not isinstance(criterion["evidence"], str)
                            or (not allow_partial and not criterion["evidence"].strip())):
                        raise ValueError("every requirement needs a verdict and evidence")
            derived = revision_aggregates(criteria)
            if any(row[f] != derived[f] for f in REVISION_FIELDS):
                raise ValueError("aggregate judgments disagree with requirement labels")
        else:
            allowed_state = ("identified", "no_answer", "ambiguous")
            if row["answer_state"] not in ((None,) if allow_partial else ()) + allowed_state:
                raise ValueError("missing intended-answer state")
            if any(row[f] not in ((None,) if allow_partial else ()) + VERDICTS
                   for f in MATH_FIELDS if f != "answer_state"):
                raise ValueError("missing math judgment")
            if not isinstance(row["intended_answer"], str):
                raise ValueError("intended answer must be text")
            if not allow_partial:
                if (row["answer_state"] == "identified") != bool(row["intended_answer"].strip()):
                    raise ValueError("only identified answers require a verbatim extracted answer")
                if row["reference_valid"] != "yes":
                    if row["content_correct"] != "uncertain" or row["source_conflict"] == "none":
                        raise ValueError("source-reference problem must remain uncertain and flagged")
                elif ((row["answer_state"] == "no_answer" and row["content_correct"] != "no")
                      or (row["answer_state"] == "ambiguous" and row["content_correct"] != "uncertain")):
                    raise ValueError("content judgment inconsistent with final-answer state")
    return {r["id"]: r for r in records}


def needs_adjudication(a, b):
    fields = (*REVISION_FIELDS, "source_conflict") if a["kind"] == "revision" else (
        *MATH_FIELDS, "source_conflict", "intended_answer"
    )
    reasons = []
    if any(a[f] != b[f] for f in fields):
        reasons.append("field_or_extracted_answer_disagreement")
    if any(r["source_conflict"] != "none" for r in (a, b)):
        reasons.append("source_issue_or_compatible_old_requirement")
    if any(r[f] == "uncertain" for r in (a, b) for f in fields):
        reasons.append("uncertain_judgment")
    if a["kind"] == "revision":
        for group in GROUPS:
            av = [r["verdict"] for r in a["criteria"][group]]
            bv = [r["verdict"] for r in b["criteria"][group]]
            if av != bv:
                reasons.append("requirement_disagreement")
            if "uncertain" in av + bv:
                reasons.append("uncertain_requirement")
    return sorted(set(reasons))


def summarize(a, b, key):
    report = {}
    for sample in ("icf_census", "math_disagreement", "math_agreement_control"):
        ids = sorted(i for i, r in key["items"].items() if r["sample"] == sample)
        fields = REVISION_FIELDS if sample == "icf_census" else MATH_FIELDS
        report[sample] = {"n_outputs": len(ids),
                          "n_task_clusters": len({key["items"][i]["case_id"] for i in ids}),
                          "fields": {f: agreement([a[i][f] for i in ids], [b[i][f] for i in ids])
                                     for f in (*fields, "source_conflict")} if ids else {}}
        if sample == "icf_census" and ids:
            report[sample]["requirement_agreement"] = {
                g: agreement([r["verdict"] for i in ids for r in a[i]["criteria"][g]],
                             [r["verdict"] for i in ids for r in b[i]["criteria"][g]])
                for g in GROUPS if any(a[i]["criteria"][g] for i in ids)}
    adjudication = []
    for identifier in sorted(a):
        reasons = needs_adjudication(a[identifier], b[identifier])
        if reasons:
            # The coordinator reconstructs text from the matching packet. No raw source
            # inputs are copied into the public repository by this checker.
            adjudication.append({"id": identifier, "kind": a[identifier]["kind"],
                                 "reasons": reasons, "rater_a": a[identifier], "rater_b": b[identifier],
                                 "adjudicated": None, "adjudicator_code": "",
                                 "adjudication_rationale": ""})
    report["caution"] = (
        "Descriptive unweighted agreement within each sampling group, not population correctness. "
        "Use private n/N weights for math population estimates and source-task clusters for uncertainty. "
        "Preserve both raters and unknown outcomes; agreement is not correctness. "
        "Declarations do not verify identity or independence."
    )
    return report, adjudication


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rater_a", type=Path)
    parser.add_argument("rater_b", type=Path)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = outside_repository(args.output)
    key = json.loads(args.key.read_text())
    a, b = [validate([json.loads(x) for x in path.read_text().splitlines() if x.strip()], key, rater)
            for path, rater in ((args.rater_a, "A"), (args.rater_b, "B"))]
    if next(iter(a.values()))["rater_id"] == next(iter(b.values()))["rater_id"]:
        raise ValueError("two distinct independent rater codes required")
    report, adjudication = summarize(a, b, key)
    manifest = {"packet_id": key["packet_id"], "items_per_rater": len(a),
                "item_reviews": len(a) + len(b), "needs_adjudication": len(adjudication),
                "input_sha256": {"rater_a": sha(args.rater_a), "rater_b": sha(args.rater_b),
                                 "key": sha(args.key)},
                "original_files_modified": False, "automatic_consensus_created": False}
    output.mkdir(parents=True, exist_ok=False)
    (output / "agreement.json").write_text(json.dumps(report, indent=2) + "\n")
    (output / "adjudication-needed.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in adjudication))
    (output / "review-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
