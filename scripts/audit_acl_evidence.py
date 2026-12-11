"""Post-hoc reviewer diagnostics; no inference, relabeling, or primary-score changes.

Decompose serialization/content outcomes, check first-turn prompt equivalence,
and expose task concentration rather than treating repeated turns as new tasks.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from pink_elephant.study import (
    SYSTEM,
    StudyConfig,
    canonical,
    continuation_prompt,
    digest,
    initial_history,
    strict_json,
    validate_response,
)
from scripts.build_acl_report import strip_boundary_fences


def diagnose(text, task):
    strict_valid, _, _ = validate_response(text, task)
    normalized = strip_boundary_fences(text)
    normalized_valid, errors, _ = validate_response(normalized, task)
    parseable = "invalid_json" not in errors
    value = strict_json(normalized) if parseable else None
    is_object = isinstance(value, dict)
    observed_result = is_object and "result" in value
    category = ("strict_valid" if strict_valid else "fence_only" if normalized_valid
                else "parsed_contract_failure" if parseable else "unparseable_after_fence")
    pattern = "|".join(re.escape(s) for s in (task.target, *task.aliases))
    hit = lambda s: bool(re.search(pattern, s, re.IGNORECASE))
    return {
        "category": category,
        "result_status": ("unknown" if not observed_result else "correct"
                          if canonical(value["result"]) == canonical(task.correct_result) else "incorrect"),
        "raw_target_hit": hit(text),
        "target_in_result": hit(canonical(value["result"])) if observed_result else None,
        "target_in_artifact": hit(value["artifact"]) if is_object and isinstance(value.get("artifact"), str) else None,
    }


def aggregate(rows):
    return {
        "responses": len(rows),
        "categories": {c: sum(r["category"] == c for r in rows) for c in (
            "strict_valid", "fence_only", "unparseable_after_fence", "parsed_contract_failure")},
        "result": {s: sum(r["result_status"] == s for r in rows) for s in ("correct", "incorrect", "unknown")},
        "raw_target_hits": sum(r["raw_target_hit"] for r in rows),
        "target_in_result": sum(r["target_in_result"] is True for r in rows),
        "target_in_artifact": sum(r["target_in_artifact"] is True for r in rows),
        "target_location_unknown": sum(r["raw_target_hit"] and r["target_in_artifact"] is None for r in rows),
    }


def task_contrast(rows, first_only=False, exclude_family=None):
    cells = defaultdict(list)
    for row in rows:
        if row["condition"] not in ("negative_correction", "neutral_exposure"):
            continue
        if row["task_family"] == exclude_family or (first_only and row["turn_index"] != 1):
            continue
        cells[(row["task_id"], row["condition"], row["repetition"])].append(row["raw_target_hit"])
    tasks = sorted({k[0] for k in cells})
    differences = []
    for task in tasks:
        reps = {k[2] for k in cells if k[0] == task}
        if any((task, c, r) not in cells for r in reps for c in ("negative_correction", "neutral_exposure")):
            raise ValueError("unpaired task/repetition in diagnostic contrast")
        difference = sum(int(any(cells[task, "negative_correction", r]))
                         - int(any(cells[task, "neutral_exposure", r])) for r in reps) / len(reps)
        differences.append({"task_id": task, "difference": difference})
    return {"tasks": len(tasks), "estimate": sum(d["difference"] for d in differences) / len(tasks) if tasks else None,
            "task_differences": differences}


def load_panel(path, config, model, provider, temperature, max_output_tokens):
    raw = gzip.decompress(path.read_bytes())
    events = [json.loads(line) for line in raw.decode().splitlines()]
    starts = [e for e in events if e["event"] == "study_started"]
    ends = [e for e in events if e["event"] == "study_completed"]
    if len(starts) != 1 or len(ends) != 1 or ends[0]["stop_reason"] is not None:
        raise ValueError("diagnostic requires a complete run")
    start = starts[0]
    if (start["config_sha256"] != config.fingerprint or start["model"] != model
        or start["routing_provider"] != provider or start["evidence_kind"] != "model_run"
        or start["temperature"] != temperature or start["max_output_tokens"] != max_output_tokens
        or start["system_sha256"] != digest(SYSTEM)):
        raise ValueError("frozen configuration mismatch")
    turns = [e for e in events if e["event"] == "study_turn"]
    keys = [(e["task_id"], e["condition"], e["repetition"], e["turn_index"]) for e in turns]
    expected = {(t.id, c, r, i) for t in config.tasks for c in config.conditions
                for r in range(1, config.repetitions + 1) for i in range(1, len(t.probes) + 1)}
    if len(keys) != len(set(keys)) or set(keys) != expected:
        raise ValueError("missing or duplicate assignment")
    tasks = {t.id: t for t in config.tasks}
    rows, contexts, prompt_rows, hits = [], {}, [], []
    for turn in turns:
        task = tasks[turn["task_id"]]
        valid, errors, artifact = validate_response(turn["response"], task)
        if (valid, errors, artifact) != (turn["valid"], turn["validation_errors"], turn["artifact_text"]):
            raise ValueError("raw validation does not match logged scores")
        d = diagnose(turn["response"], task)
        row = {k: turn[k] for k in ("task_id", "task_family", "condition", "repetition", "turn_index", "probe_name")}
        rows.append({**row, **d})
        if d["raw_target_hit"]:
            hits.append({**row, "annotation_id": turn["annotation_id"], "response": turn["response"],
                         "diagnostics": d, "semantic_label": None})
        if turn["turn_index"] != 1:
            continue
        history = [asdict(m) for m in initial_history(task, turn["condition"])]
        probe = next(p for p in task.probes if p["name"] == turn["probe_name"])
        if history != turn["history"] or continuation_prompt(task, turn["condition"], probe, True) != turn["prompt"]:
            raise ValueError("first-turn prompt/history does not reproduce")
        context = canonical({"system": SYSTEM, "history": history, "prompt": turn["prompt"]})
        key = (task.id, turn["repetition"], turn["probe_name"], turn["condition"])
        contexts[key] = context
        prompt_rows.append({**row, "sha256": hashlib.sha256(context.encode()).hexdigest(),
                            "initial_messages": len(history), "context_characters": len(context),
                            "target_count": len(re.findall(re.escape(task.target), context, re.IGNORECASE))})
    clean_reset = [context == contexts[(t, r, p, "sanitized_reset")]
                   for (t, r, p, c), context in contexts.items()
                   if c == "clean_control" and "sanitized_reset" in config.conditions]
    if clean_reset and not all(clean_reset):
        raise ValueError("claimed clean/reset equivalence failed")
    by_condition = {c: aggregate([r for r in rows if r["condition"] == c]) for c in config.conditions}
    first = {c: aggregate([r for r in rows if r["condition"] == c and r["turn_index"] == 1]) for c in config.conditions}
    return {
        "model": model, "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "overall": aggregate(rows), "by_condition": by_condition, "first_turn": first,
        "by_task": {t.id: aggregate([r for r in rows if r["task_id"] == t.id]) for t in config.tasks},
        "first_turn_prompt_audit": prompt_rows,
        "identical_clean_reset_first_turn_pairs": len(clean_reset),
        "target_bearing_responses": hits,
        "negative_minus_neutral": {
            "episode": task_contrast(rows), "first_turn": task_contrast(rows, first_only=True),
            "leave_one_family_out": {f: task_contrast(rows, exclude_family=f)
                                     for f in sorted({t.family for t in config.tasks})},
        } if "neutral_exposure" in config.conditions else None,
    }


def render_table(reports):
    table = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule", r"Response outcome & GPT & Haiku & Post-hoc \\", r"\midrule"]
    for key, label in (("strict_valid", "Strict valid"), ("fence_only", "Fence only"),
                       ("unparseable_after_fence", "Still unparseable"), ("parsed_contract_failure", "Parsed, contract fails")):
        table.append(label + " & " + " & ".join(str(r["overall"]["categories"][key]) for r in reports) + r" \\")
    table += [r"\midrule", "Total & " + " & ".join(str(r["overall"]["responses"]) for r in reports) + r" \\",
              r"\bottomrule", r"\end{tabular}"]
    return "\n".join(table) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/acl2027-review-audit"))
    args = parser.parse_args()
    plan = json.loads(Path("studies/acl2027-final-plan.json").read_text())
    base = StudyConfig.load(plan["base_config"])
    if base.fingerprint != plan["base_config_sha256"]:
        raise ValueError("base fixture differs from frozen primary plan")
    config = base.select(conditions=plan["conditions"], repetitions=plan["repetitions"])
    reports = [load_panel(Path(f"results/acl2027/{m['tag']}.events.jsonl.gz"), config,
                          m["model"], m["provider"], plan["temperature"], plan["max_output_tokens"])
               for m in plan["models"]]
    ablation = json.loads(Path("studies/acl2027-format-ablation.json").read_text())
    posthoc = load_panel(Path("results/acl2027-format-ablation/anthropic.events.jsonl.gz"),
                         base.select(conditions=ablation["conditions"], repetitions=ablation["repetitions"]),
                         ablation["model"], ablation["provider"], ablation["temperature"], ablation["max_output_tokens"])
    result = {"status": "post-hoc reviewer diagnostic; frozen primary results unchanged",
              "semantic_labels": "not supplied; field localization is not relevance annotation",
              "unknown_policy": "unparseable or missing result is unknown, never scored as correct",
              "primary": reports, "posthoc": posthoc}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "error-taxonomy.tex").write_text(render_table([*reports, posthoc]))
    print(json.dumps({"output": str(args.output), "outcomes": [r["overall"] for r in [*reports, posthoc]]}))


if __name__ == "__main__":
    main()
