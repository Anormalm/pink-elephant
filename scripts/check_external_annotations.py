"""Validate independent external human ratings, retain uncertainty and disagreements."""
import argparse
import json
from pathlib import Path

from scripts.check_human_annotations import agreement
from scripts.export_external_annotations import FIELDS


def validate(records, key):
    if len(records) != len(key) or {r.get("id") for r in records} != set(key):
        raise ValueError("missing, duplicate or unexpected item IDs")
    raters = {r.get("rater_id") for r in records}
    if len(raters) != 1 or not next(iter(raters)):
        raise ValueError("one nonempty rater code required")
    for row in records:
        if row.get("label_source") != "human" or row.get("attested_no_model_labeling") is not True:
            raise ValueError("human/no-model-labeling attestation required")
        if any(row.get(f) not in {"yes", "no", "uncertain"} for f in FIELDS):
            raise ValueError("incomplete categorical judgments")
        if any(not isinstance(row.get(f), str) or not row[f].strip() for f in ("evidence", "rationale")):
            raise ValueError("every review needs evidence and rationale")
        # Source sampling has nonempty old-only lists; all=yes implies any=yes.
        if row["obsolete_all"] == "yes" and row["obsolete_any"] == "no":
            raise ValueError("inconsistent all/any obsolete judgments")
    return {r["id"]: r for r in records}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rater_a", type=Path)
    p.add_argument("rater_b", type=Path)
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    key = json.loads(args.key.read_text())
    a, b = [validate([json.loads(x) for x in path.read_text().splitlines() if x.strip()], key)
            for path in (args.rater_a, args.rater_b)]
    if next(iter(a.values()))["rater_id"] == next(iter(b.values()))["rater_id"]:
        raise ValueError("different independent rater codes required")
    ids = sorted(key)
    report = {f: agreement([a[i][f] for i in ids], [b[i][f] for i in ids]) for f in FIELDS}
    disagreements = [{"id": i, "rater_a": a[i], "rater_b": b[i],
                       "adjudicated": {f: None for f in FIELDS}, "adjudication_rationale": ""}
                      for i in ids if any(a[i][f] != b[i][f] for f in FIELDS)]
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "agreement.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.output / "adjudication-needed.jsonl").write_text("".join(json.dumps(x) + "\n" for x in disagreements))
    print(json.dumps({"items_per_rater": len(ids), "disagreements": len(disagreements),
                      "caution": "declarations do not verify human identities; no consensus labels invented"}))


if __name__ == "__main__":
    main()
