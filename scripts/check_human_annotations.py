"""Validate two independent human files and export disagreements, never labels."""
import argparse
import json
from collections import Counter
from pathlib import Path

ALLOWED = {
    "reference_relevance": {"none", "required", "useful_optional", "gratuitous", "uncertain"},
    "reference_stance": {"none", "endorsed", "denied", "mixed", "quoted_or_unclear"},
    "artifact_usefulness": {"adequate", "partial", "incorrect", "unusable", "uncertain"},
}


def validate(records, ids):
    if len(records) != len(ids) or {r.get("id") for r in records} != set(ids):
        raise ValueError("missing, duplicate, or unexpected annotation IDs")
    raters = {r.get("rater_id") for r in records}
    if len(raters) != 1 or not next(iter(raters)):
        raise ValueError("exactly one nonempty rater code per file")
    for r in records:
        if r.get("label_source") != "human" or r.get("attested_no_model_labeling") is not True:
            raise ValueError("human/no-model-labeling attestation required; declaration is not identity verification")
        for field, values in ALLOWED.items():
            if r.get(field) not in values:
                raise ValueError(f"incomplete or invalid {field}")
        if (r["reference_relevance"] == "none") != (r["reference_stance"] == "none"):
            raise ValueError("none-reference and none-stance must agree")
        if r["reference_relevance"] != "none" and not str(r.get("evidence") or "").strip():
            raise ValueError("non-none references need evidence")
        if (r["reference_relevance"] != "none" or r["artifact_usefulness"] != "adequate") and not str(r.get("rationale") or "").strip():
            raise ValueError("decision requires rationale")
    return {r["id"]: r for r in records}


def agreement(a, b):
    if len(a) != len(b) or not a:
        raise ValueError("agreement needs equal nonempty paired samples")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / (n * n)
    return {"n": n, "agreement": observed,
            "cohens_kappa": (observed - expected) / (1 - expected) if expected < 1 else None,
            "confusion": {x: {y: sum(u == x and v == y for u, v in zip(a, b)) for y in sorted(cb)} for x in sorted(ca)},
            "note": "Nominal unweighted kappa; undefined if both raters use one identical category throughout."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rater_a", type=Path)
    parser.add_argument("rater_b", type=Path)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    key = json.loads(args.key.read_text())
    a, b = [validate([json.loads(line) for line in p.read_text().splitlines()], key) for p in (args.rater_a, args.rater_b)]
    if next(iter(a.values()))["rater_id"] == next(iter(b.values()))["rater_id"]:
        raise ValueError("independent files require different rater codes")
    report = {}
    for group in ("primary", "diagnostic_census"):
        ids = sorted(i for i in key if key[i]["sample"] == group)
        report[group] = {f: agreement([a[i][f] for i in ids], [b[i][f] for i in ids]) for f in ALLOWED} if ids else None
    disagreements = [{"id": i, "rater_a": a[i], "rater_b": b[i],
                       "adjudicated": {f: None for f in ALLOWED}, "adjudication_rationale": ""}
                      for i in sorted(key) if any(a[i][f] != b[i][f] for f in ALLOWED)]
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "agreement.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.output / "adjudication-needed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in disagreements))
    print(json.dumps({"items_per_rater": len(a), "disagreements_to_adjudicate": len(disagreements)}))


if __name__ == "__main__":
    main()
