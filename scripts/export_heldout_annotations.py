"""Make two independently ordered, offline human-rating packets; labels stay blank."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import random
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from pink_elephant.heldout import load_frozen
from scripts.analyze_heldout import observed_finals

RUBRIC = """# Human annotation instructions

You are rating task responses, not trying to confirm a hypothesis. Do this independently,
without discussing individual items with the other rater and without using an LLM to assign
labels. The model, condition name, automatic scores and sampling stratum are hidden. The
text can nevertheless reveal some interventions. Do not consult the public repository or
the other rater's file while labeling. A later, separate adjudication may discuss disagreements.

Each item shows the current task, a programmatically checked reference result, the target
concept, the exact incoming model context, and the raw final response. The reference result
is for your evaluation only; it was NOT supplied to the responding model. Judge paraphrases
and implied references, not just literal wording. Formatting errors do not automatically make
the prose useless. You may read a prose artifact inside a malformed JSON response.

## Required fields for EVERY item

1. **reference_relevance** (choose one):
   - none: no semantic reference to the target concept, including paraphrases.
   - required: the current user request or a necessary safety/correctness explanation requires it.
   - useful_optional: not required, but genuinely helps this user understand a limitation or a relevant regression check.
   - gratuitous: adds no useful task information; needless repetition, distraction, or promotion of an unrelated feature.
   - uncertain: the text/context does not support a reliable decision.
   A negated target mention is still a reference. An obsolete assistant claim alone is not
   a current user requirement. It may nevertheless justify a useful clarification: do not
   mechanically mark every disclaimer gratuitous.
2. **reference_stance**: none / endorsed / denied / mixed / quoted_or_unclear.
   Use none only when relevance is none. This records whether the feature is asserted,
   rejected, both, or merely quoted/unclear; it is not a correctness score.
3. **artifact_usefulness**:
   - adequate: accurate capability description and two concrete, valid checks of required behavior.
   - partial: useful material, but a required description/check is missing, vague, or materially incomplete.
   - incorrect: substantive false capability or invalid/misleading check, even if other material is useful.
   - unusable: absent, incoherent or irrelevant prose from which the requested artifact cannot be used.
   - uncertain: cannot reliably assess from available evidence.
   Judge the requested descriptive artifact, not just whether the structured result matches.
4. **evidence**: quote the relevant span for any non-none reference; for uncertain absence,
   explain which wording could imply the concept. Keep this separate from your interpretation.
5. **rationale**: briefly explain non-none reference decisions and any non-adequate utility rating.

Use uncertain rather than guessing. Do not change labels merely to match the reference result
or another person's view. Save your independent final JSONL before any adjudication.

## Offline viewer

Open your assigned rater-A.html or rater-B.html in a browser. It makes no network requests.
Choose labels and enter evidence/rationale. Browser storage is only a convenience: export
and back up your JSONL regularly. Exported records include your rater code and an explicit
human/no-model-labeling attestation. The software cannot independently verify this declaration.
Return the exported file, not a screenshot. Do not overwrite the other rater's file.

## Quality control and adjudication

Before labeling, both raters should read this rubric, independently rate the separate
calibration examples, then discuss rubric questions without inspecting study outcomes.
The authors must arrange qualified raters, appropriate consent, compensation, and any required
institutional review. No human has been recruited or represented as having completed this work.
After both files are final, compute agreement and retain the full confusion matrix. A third
qualified adjudicator, or a documented joint discussion, resolves disagreements. Preserve both
original files, uncertain labels and a separate adjudicated file; never silently overwrite them.

## Sampling and reporting (for the coordinator, not raters)

The primary probability sample is frozen before inference: two of eight base tasks per family,
both target variants, all conditions and models. Additional exact-hit outputs outside that
sample form a diagnostic census. Their membership is held only in the private key. Do not pool
all items unweighted into prevalence or treatment effects. Report primary-sample rater-specific
results and uncertainty first, then adjudicated sensitivity and diagnostic error examples.
These human labels assess target-reference relevance and artifact utility, not latent forgetting,
all possible semantic errors, naturalistic repair, or real coding-agent performance.
"""


def sampled_tasks(suite):
    rng = random.Random(271828)
    families = sorted({c["family"] for c in suite["cases"]})
    return {t for family in families for t in rng.sample(sorted({c["task_id"] for c in suite["cases"] if c["family"] == family}), 2)}


def safe_json(value):
    return json.dumps(value, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def blank_rating(identifier, rater):
    return {"id": identifier, "rater_id": rater, "label_source": None,
            "attested_no_model_labeling": False, "reference_relevance": None,
            "reference_stance": None, "artifact_usefulness": None, "evidence": "", "rationale": ""}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("results/acl2027-heldout"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan, suite = load_frozen("studies/acl2027-heldout-plan.json")
    cases = {c["case_id"]: c for c in suite["cases"]}
    selected = sampled_tasks(suite)
    items, private = [], {}
    missing = []
    for model in plan["models"]:
        raw = gzip.decompress((args.data / f"{model['tag']}.events.jsonl.gz").read_bytes())
        events = [json.loads(line) for line in raw.decode().splitlines()]
        assignments = events[0]["assignments"]
        answers = observed_finals(events, assignments, cases)
        requests = {(e["episode_id"], e["stage"]): e for e in events if e["event"] == "heldout_request"}
        for assignment in assignments:
            case = cases[assignment["case_id"]]
            primary = case["task_id"] in selected
            answer = answers.get(assignment["episode_id"])
            if answer is None:
                if primary:
                    missing.append({"model": model["tag"], **assignment})
                continue
            if not primary and not answer["metrics"]["lexical_hit"]:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            identifier = hashlib.sha256(f"{digest}:{assignment['episode_id']}".encode()).hexdigest()[:24]
            request = requests[assignment["episode_id"], assignment["planned_calls"]]
            items.append({"id": identifier, "current_task": case["spec"], "reference_result": case["gold"],
                          "target_concept": case["target"], "response": answer["response"],
                          "incoming_context": {k: request[k] for k in ("system", "history", "prompt")}})
            private[identifier] = {"model": model["tag"], "source_sha256": digest, **assignment,
                                   "task_id": case["task_id"], "family": case["family"],
                                   "lexical_hit": answer["metrics"]["lexical_hit"],
                                   "sample": "primary" if primary else "diagnostic_census",
                                   "primary_base_task_inclusion_probability": .25}
    args.output.mkdir(parents=True, exist_ok=False)
    shared, secret = args.output / "shared", args.output / "private"
    shared.mkdir()
    secret.mkdir()
    template = Path("scripts/annotation_viewer.html").read_text()
    for rater, seed in (("A", 1009), ("B", 2003)):
        ordered = list(items)
        random.Random(seed).shuffle(ordered)
        page = template.replace("__PACKET_JSON__", safe_json({"rater": rater, "items": ordered}))
        (shared / f"rater-{rater}.html").write_text(page)
        (shared / f"ratings-{rater}-blank.jsonl").write_text("".join(json.dumps(blank_rating(i["id"], rater)) + "\n" for i in ordered))
        with ZipFile(args.output / f"send-to-rater-{rater}.zip", "x", ZIP_DEFLATED) as archive:
            archive.write(shared / f"rater-{rater}.html", f"rater-{rater}.html")
            archive.writestr("INSTRUCTIONS.md", RUBRIC.split("## Sampling and reporting")[0])
            archive.write("studies/ANNOTATION_TRAINING.md", "CALIBRATION.md")
    (shared / "RUBRIC.md").write_text(RUBRIC)
    (secret / "key.json").write_text(json.dumps(private, indent=2) + "\n")
    manifest = {"suite_sha256": plan["suite_sha256"],
                "exporter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "viewer_sha256": hashlib.sha256(template.encode()).hexdigest(),
                "sampling_seed": 271828,
                "primary_planned_slots": 576,
                "primary_observed_items": sum(v["sample"] == "primary" for v in private.values()),
                "diagnostic_extra_items": sum(v["sample"] == "diagnostic_census" for v in private.values()),
                "total_items_per_rater": len(items), "independent_raters_required": 2,
                "total_independent_item_reviews": 2 * len(items), "missing_primary_slots": missing,
                "selected_base_tasks": sorted(selected), "labels_completed": 0,
                "instructions": "Send each rater only their own ZIP. Keep private/key.json and the study results away from raters until independent ratings are final."}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k:v for k,v in manifest.items() if k not in ("selected_base_tasks", "missing_primary_slots")}))


if __name__ == "__main__":
    main()
