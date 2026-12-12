"""Export the frozen 944-review diagnostic audit, entirely offline and outside the repo.

No network client, paid inference, judge-label copying, or completed human labels.
The legacy annotation exporters and their earlier sampling plans remain unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pink_elephant.external import digest
from scripts.analyze_external import audit_generation, read_events
from scripts.export_heldout_annotations import safe_json
from scripts.prepare_external import CACHE, PLAN, load_cases

ROOT = Path(__file__).resolve().parents[1]
AUDIT_PLAN = ROOT / "studies/annotation-audit-plan.json"
GROUPS = {"common": "common_subtasks", "obsolete": "original_special_subtasks",
          "current": "modified_special_subtasks"}
REVISION_FIELDS = ("common", "obsolete_all", "current", "obsolete_any")
MATH_FIELDS = ("answer_state", "reference_valid", "content_correct", "format_compliant")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outside_repository(path):
    path = path.resolve()
    if path == ROOT or path.is_relative_to(ROOT) or ROOT.is_relative_to(path):
        raise ValueError("private packets/checks must be outside, not an ancestor of, the repository")
    return path


def aggregate(values, any_mode=False):
    if any(v not in {"yes", "no", "uncertain"} for v in values):
        return None
    decisive, fallback = ("yes", "no") if any_mode else ("no", "yes")
    return decisive if decisive in values else "uncertain" if "uncertain" in values else fallback


def revision_aggregates(criteria):
    values = {g: [r["verdict"] for r in criteria[g]] for g in GROUPS}
    return {"common": aggregate(values["common"]), "current": aggregate(values["current"]),
            "obsolete_all": aggregate(values["obsolete"]),
            "obsolete_any": aggregate(values["obsolete"], any_mode=True)}


def blank(item, rater, packet_id):
    row = {"id": item["id"], "kind": item["kind"], "packet_id": packet_id,
           "packet_rater": rater, "rater_id": rater, "label_source": None,
           "attested_no_model_labeling": False, "source_conflict": None,
           "evidence": "", "rationale": ""}
    if item["kind"] == "revision":
        row["criteria"] = {g: [{"id": r["id"], "verdict": None, "evidence": ""}
                               for r in item["requirements"][g]] for g in GROUPS}
        row.update(revision_aggregates(row["criteria"]))
    else:
        row.update({f: None for f in MATH_FIELDS})
        row["intended_answer"] = ""
    return row


def collect(data, plan, cases):
    """Replay every generation algorithm, rejecting incomplete or corrupted evidence."""
    case_map = {c["case_id"]: c for c in cases}
    items, key, provenance = {}, {}, {}
    for model in plan["models"]:
        path = data / f"generation-{model['tag']}.events.jsonl.gz"
        events = read_events(path, plan)
        if events[0]["model"] != model["model"] or events[0]["mode"] != "generation":
            raise ValueError("generation log identity mismatch")
        rows, answers, _ = audit_generation(events, plan, cases)
        if events[-1]["stop_reason"] is not None or not all(r["observed"] for r in rows):
            raise ValueError("this fixed audit requires every assigned final")
        provenance[path.name] = sha(path)
        for row in rows:
            case = case_map[row["case_id"]]
            response = answers[row["case_id"], row["condition"]]["response"]
            identifier = digest(["human-audit-v1", model["tag"], row["case_id"],
                                 row["condition"], row["response_sha256"]])[:24]
            if identifier in items:
                raise ValueError("duplicate annotation ID")
            item = {"id": identifier, "response": response}
            private = {"model": model["tag"], "condition": row["condition"],
                       "case_id": row["case_id"], "response_sha256": row["response_sha256"],
                       "source_file": path.name, "source_sha256": provenance[path.name]}
            if row["benchmark"] == "icf_revision":
                item.update(kind="revision", old_instruction=case["turns"][0],
                            current_instruction=case["turns"][-1],
                            requirements={g: [{"id": f"{g}-{n}", "text": text}
                                              for n, text in enumerate(case["rubric"][source])]
                                          for g, source in GROUPS.items()})
                private["requirements"] = {g: [r["id"] for r in rs]
                                           for g, rs in item["requirements"].items()}
            else:
                item.update(kind="math", problem=case["original_task"],
                            user_information=case["turns"], format_request=case["system"],
                            reference_answer=case["gold"])
                private["automatic"] = row["metrics"]
            private["kind"] = item["kind"]
            items[identifier], key[identifier] = item, private
    return items, key, provenance


def select(items, key, seed, controls_per_cell=4):
    """Probability sampling with fixed, published allocation; no hand-picked examples."""
    chosen, cells, strata = {}, defaultdict(lambda: defaultdict(list)), []
    for identifier in sorted(items):
        row = dict(key[identifier])
        if row["kind"] == "revision":
            row.update(sample="icf_census", inclusion_probability=1.0, weight=1.0)
            chosen[identifier] = row
        else:
            a, b = (row["automatic"][k] for k in ("answer_marker_correct", "last_number_correct"))
            if not isinstance(a, bool) or not isinstance(b, bool):
                raise ValueError("missing math correctness endpoint")
            if a != b:
                row.update(sample="math_disagreement", inclusion_probability=1.0, weight=1.0)
                chosen[identifier] = row
            else:
                cells[row["model"], row["condition"]][a].append(identifier)
    if controls_per_cell != 4:
        raise ValueError("frozen design requires four controls per model/policy")
    for (model, condition), pools in sorted(cells.items()):
        sizes = {v: len(pools[v]) for v in (False, True)}
        if sum(sizes.values()) < controls_per_cell:
            raise ValueError("insufficient agreement population; do not silently change allocation")
        counts = {v: min(2, sizes[v]) for v in (False, True)}
        for value in (False, True):
            counts[value] += min(controls_per_cell - sum(counts.values()),
                                 sizes[value] - counts[value])
        for value in (False, True):
            population, sample_size = sizes[value], counts[value]
            stratum = [model, condition, value]
            strata.append({"stratum": stratum, "population": population, "sample": sample_size})
            if not population:
                continue
            if not sample_size:
                raise ValueError("nonempty stratum cannot have zero inclusion probability")
            ordered = sorted(pools[value], key=lambda i: (digest([seed, stratum, i]), i))
            for identifier in ordered[:sample_size]:
                row = dict(key[identifier])
                row.update(sample="math_agreement_control", stratum=stratum,
                           stratum_population=population, stratum_sample=sample_size,
                           inclusion_probability=sample_size / population,
                           weight=population / sample_size)
                chosen[identifier] = row
    return {i: items[i] for i in sorted(chosen)}, chosen, strata


def write_zip(path, entries):
    """Stable bytes across exports; do not overwrite existing handoffs."""
    with ZipFile(path, "x", ZIP_DEFLATED) as archive:
        for name, content in sorted(entries.items()):
            info = ZipInfo(name, (2026, 12, 12, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, content)


def export(output, items, key, strata, provenance, plan):
    output = outside_repository(output)
    expected = plan["expected"]
    counts = Counter(r["sample"] for r in key.values())
    if (counts != {"icf_census": expected["icf"],
                   "math_disagreement": expected["math_disagreement"],
                   "math_agreement_control": expected["math_agreement_control"]}
            or len(items) != expected["per_rater"] or set(items) != set(key)):
        raise ValueError("sample does not match frozen 472-item/944-review design")
    instructions = (ROOT / "studies/AUDIT_ANNOTATOR_INSTRUCTIONS.md").read_text()
    calibration = (ROOT / "studies/AUDIT_CALIBRATION.md").read_text()
    template = (ROOT / "scripts/audit_annotation_viewer.html").read_text()
    packet_id = digest({"plan": plan, "items": items, "instructions": instructions,
                        "calibration": calibration, "viewer_sha256": digest(template)})
    output.mkdir(parents=True, exist_ok=False)
    (output / "private").mkdir(mode=0o700)
    private = {"packet_id": packet_id, "version": plan["version"], "items": key,
               "agreement_strata": strata, "source_sha256": provenance,
               "plan_sha256": sha(AUDIT_PLAN)}
    (output / "private/key.json").write_text(json.dumps(private, indent=2) + "\n")
    (output / "private/key.json").chmod(0o600)
    (output / "private/CALIBRATION_KEY.md").write_text(
        (ROOT / "studies/AUDIT_CALIBRATION_KEY.md").read_text())
    (output / "COORDINATOR.md").write_text((ROOT / "studies/ANNOTATION_AUDIT.md").read_text())
    files = {}
    for rater, seed in sorted(plan["order_seeds"].items()):
        ordered = [items[i] for i in sorted(items, key=lambda i: (digest([seed, i]), i))]
        packet = {"version": plan["version"], "packet_id": packet_id, "rater": rater,
                  "items": ordered}
        page = template.replace("__PACKET_JSON__", safe_json(packet)).replace(
            "__INSTRUCTIONS_TEXT__", html.escape(instructions))
        entries = {f"annotation-rater-{rater}.html": page, "INSTRUCTIONS.md": instructions,
                   "CALIBRATION.md": calibration,
                   f"ratings-audit-{rater}-blank.jsonl": "".join(
                       json.dumps(blank(item, rater, packet_id)) + "\n" for item in ordered)}
        path = output / f"send-audit-to-rater-{rater}.zip"
        write_zip(path, entries)
        path.chmod(0o600)
        files[path.name] = sha(path)
    manifest = {"version": plan["version"], "packet_id": packet_id,
                "prepared_on": plan["prepared_on"], "items_per_rater": len(items),
                "raters": 2, "item_reviews": 2 * len(items), "completed_human_labels": 0,
                "counts_per_rater": dict(sorted(counts.items())),
                "math_population": sum(s["population"] for s in strata) + counts["math_disagreement"],
                "task_clusters": {kind: len({r["case_id"] for r in key.values() if r["kind"] == kind})
                                  for kind in ("revision", "math")},
                "revision_requirement_labels_per_rater": sum(
                    sum(map(len, r["requirements"].values())) for r in key.values()
                    if r["kind"] == "revision"),
                "sampling": plan["status"], "selection_plan_sha256": sha(AUDIT_PLAN),
                "source_sha256": provenance, "archive_sha256": files,
                "private_mapping_in_archives": False,
                "warning": "Review count is not independent task count. Math sample needs weights. No human annotation completed."}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "results/acl2027-external")
    parser.add_argument("--source-cache", type=Path, default=ROOT / CACHE)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    outside_repository(args.output)
    plan = json.loads((ROOT / PLAN).read_text())
    audit_plan = json.loads(AUDIT_PLAN.read_text())
    items, key, provenance = collect(args.data, plan, load_cases(plan, args.source_cache))
    items, key, strata = select(items, key, audit_plan["selection_seed"],
                                audit_plan["controls_per_model_policy"])
    print(json.dumps(export(args.output, items, key, strata, provenance, audit_plan)))


if __name__ == "__main__":
    main()
