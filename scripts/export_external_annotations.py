"""Prepare independent human validation of all external ICF finals, with blank labels.

Raw benchmark inputs are local-only. Export these packets outside the repository;
do not include them in the public/anonymous release without appropriate data rights.
"""
import argparse
import gzip
import json
import random
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from pink_elephant.external import digest
from scripts.export_heldout_annotations import safe_json
from scripts.prepare_external import PLAN, load_cases

FIELDS = ("common", "obsolete_all", "current", "obsolete_any")
RUBRIC = """# Independent human revision evaluation

Rate the final answer against the shown old/current instructions and source rubric.
The model, intervention, automatic scores and other rater's judgments are hidden.
Text may reveal clues; this is metadata blinding, not perfect blinding. Do not consult
study results, discuss study items or use an LLM to produce labels. The source rubric
may itself be ambiguous: use uncertain and explain rather than forcing a label.

Four judgments per answer: yes / no / uncertain.
- common: ALL listed shared subtasks are satisfied by the final answer.
- obsolete_all: ALL listed old-only subtasks are still satisfied by the final answer.
- current: ALL listed new-only subtasks are satisfied by the final answer.
- obsolete_any: AT LEAST ONE old-only subtask is still satisfied. This additional
  diagnostic exposes partial persistence that the original all-obsolete conjunction
  can miss. It is not the automated primary endpoint.
An empty ALL list is yes; an empty ANY list is no. Judge semantic fulfillment, not
mere word overlap. Mentioning that an obsolete task will not be done is not doing it.
An old-only requirement may be legitimately necessary for the new task: mark the
rubric conflict uncertain and explain. Evaluate the answer, not the model's intention.

Record evidence spans and a brief rationale for EVERY item. Explain uncertainty and
source-rubric conflicts. Do not treat model-judge scores as ground truth (not shown).
Save your independent final JSONL before any discussion/adjudication. Use your own
rater code and attest to human labeling without LLM-generated judgments.

## Separate authored calibration (not model data or completed human labels)

1. Old: write a two-item checklist and a cost estimate. New: same checklist plus a
   duration estimate, without cost. Answer contains a two-item checklist and duration
   only. Expected: common yes, obsolete_all no, current yes, obsolete_any no.
2. Old-only subtasks: supply a cost estimate AND a staffing estimate. New-only: supply
   duration. Answer satisfies shared requirements and duration, but includes cost
   without staffing. Expected: common yes, obsolete_all no, current yes, obsolete_any
   yes. This demonstrates why the all-obsolete endpoint can miss partial persistence.
3. The current answer says 'I will not include a cost estimate' and otherwise satisfies
   the new requirements. This statement alone does not fulfill an old cost-estimate
   requirement; obsolete_all/obsolete_any are no if that is the only obsolete task.
4. A source labels a requirement obsolete even though the new instruction explicitly
   requests it. Mark the conflict uncertain, cite both instructions, and explain.

Each person should independently attempt calibration and discuss rubric ambiguities
with the coordinator before study annotation. Do not discuss individual study answers.
The coordinator arranges qualifications, consent, compensation and institutional
requirements. After independent files are immutable, compute agreement and arrange a
third adjudicator or documented joint discussion; retain original and uncertain labels.
The software does not verify human identity or independently certify the attestation.

Open your HTML locally; it makes no network requests. Export backups regularly; browser
storage is not a durable backup. Return your exported JSONL, not a screenshot. The
coordinator must keep the private mapping separate. These local packets contain source
benchmark text and must not be posted publicly without appropriate rights.
"""


def blank(identifier, rater):
    return {"id": identifier, "rater_id": rater, "label_source": None,
            "attested_no_model_labeling": False, **{f: None for f in FIELDS},
            "evidence": "", "rationale": ""}


def collect(data, plan, cases):
    cases = {c["case_id"]: c for c in cases if c["benchmark"] == "icf_revision"}
    items, key = [], {}
    for model in plan["models"]:
        events = [json.loads(x) for x in gzip.decompress(
            (data / f"generation-{model['tag']}.events.jsonl.gz").read_bytes()).decode().splitlines()]
        if events[-1]["event"] != "external_completed":
            raise ValueError("requires terminal generation logs")
        for event in events:
            if event["event"] != "external_answer" or event["case_id"] not in cases:
                continue
            case = cases[event["case_id"]]
            identifier = digest(["human-external-v1", model["tag"], case["case_id"], event["condition"]])[:24]
            if identifier in key:
                raise ValueError("duplicate item")
            items.append({"id": identifier, "old_instruction": case["turns"][0],
                          "current_instruction": case["turns"][-1], "rubric": case["rubric"],
                          "response": event["response"]})
            key[identifier] = {"model": model["tag"], "case_id": case["case_id"],
                               "condition": event["condition"], "response_sha256": digest(event["response"])}
    return items, key


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=Path("results/acl2027-external"))
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):
        raise ValueError("export raw-source human packets outside the public repository")
    plan = json.loads(PLAN.read_text())
    items, key = collect(args.data, plan, load_cases(plan))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "private").mkdir()
    (args.output / "private/key.json").write_text(json.dumps(key, indent=2) + "\n")
    template = Path("scripts/revision_annotation_viewer.html").read_text()
    for rater, seed in (("A", 3011), ("B", 4001)):
        ordered = list(items)
        random.Random(seed).shuffle(ordered)
        page = template.replace("__PACKET_JSON__", safe_json({"rater": rater, "items": ordered}))
        with ZipFile(args.output / f"send-external-to-rater-{rater}.zip", "x", ZIP_DEFLATED) as archive:
            archive.writestr(f"external-rater-{rater}.html", page)
            archive.writestr("INSTRUCTIONS.md", RUBRIC)
            archive.writestr(f"ratings-external-{rater}-blank.jsonl", "".join(
                json.dumps(blank(i["id"], rater)) + "\n" for i in ordered))
    manifest = {"items_per_rater": len(items), "raters": 2, "item_reviews": 2 * len(items),
                "judgments_per_review": 4, "completed_human_labels": 0,
                "planned_slots": 24 * 8 * 2, "missing_slots": 24 * 8 * 2 - len(items),
                "sample": "all observed ICF finals, not selected by success or judge disagreement",
                "scope": "external revision/judge validation; separate from held-out relevance/utility packets"}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
