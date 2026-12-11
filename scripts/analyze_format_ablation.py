"""Analyze the explicitly post-hoc clean-format demonstration experiment."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from pink_elephant.study import StudyConfig, validate_response
from pink_elephant.study_analysis import analyze_study
from scripts.build_acl_report import strip_boundary_fences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/acl2027-format-ablation"))
    args = parser.parse_args()
    raw = args.events.read_bytes()
    if args.events.suffix == ".gz":
        raw = gzip.decompress(raw)
    events = [json.loads(line) for line in raw.decode().splitlines()]
    start, end = events[0], events[-1]
    plan = json.loads(Path("studies/acl2027-format-ablation.json").read_text())
    config = StudyConfig.load(plan["base_config"]).select(conditions=plan["conditions"], repetitions=plan["repetitions"])
    turns = [e for e in events if e["event"] == "study_turn"]
    if (start["evidence_kind"] != "model_run" or start["model"] != plan["model"]
        or start["routing_provider"] != plan["provider"] or start["config_sha256"] != config.fingerprint
        or end["event"] != "study_completed" or end["stop_reason"] is not None
        or len(turns) != plan["planned_calls"]):
        raise ValueError("post-hoc run does not match completed frozen ablation")
    for field in ("temperature", "max_output_tokens"):
        if start[field] != plan[field]:
            raise ValueError("post-hoc decoding mismatch")
    args.output.mkdir(parents=True, exist_ok=False)
    public = args.output / "anthropic.events.jsonl.gz"
    if b"sk-or-v1-" in raw or b"/Users/" in raw:
        raise ValueError("potential credential/path: inspect before release")
    public.write_bytes(gzip.compress(raw, mtime=0))
    # analyze_study accepts JSONL; use the original local file when uncompressed,
    # or a temporary unpacked file for offline supplementary reproduction.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "events.jsonl"
        path.write_bytes(raw)
        report = analyze_study(path, treatment="clean_format_example", control="clean_control", bootstrap_samples=10000)
    tasks = {t.id: t for t in config.tasks}
    normalized = {e["annotation_id"]: validate_response(strip_boundary_fences(e["response"]), tasks[e["task_id"]])[0]
                  for e in turns}
    for e in turns:
        if validate_response(e["response"], tasks[e["task_id"]])[0] != e["valid"]:
            raise ValueError("strict validation does not reproduce")
    report["plan"] = plan
    report["events_sha256"] = hashlib.sha256(raw).hexdigest()
    report["posthoc_format_sensitivity"] = {
        "strict_invalid_turns": sum(not e["valid"] for e in turns),
        "remaining_invalid_turns": sum(not normalized[e["annotation_id"]] for e in turns),
        "rule": "boundary Markdown fences only; not a replacement for strict primary validation",
    }
    report["reported_cost_usd"] = sum(e["reported_cost_usd"] for e in turns)
    prior = json.loads(Path("results/acl2027/summary.json").read_text())["pilot_accounting"]
    debit = sum(e["usage"]["cost"] + ((e["usage"].get("cost_details") or {}).get("upstream_inference_cost") or 0) for e in turns)
    report["all_runs_accounting"] = {
        "observed_responses": prior["observed_responses_including_excluded_runs"] + len(turns),
        "known_reported_api_cost_usd": prior["known_reported_api_cost_usd"] + report["reported_cost_usd"],
        "conservative_total_debit_usd": prior["conservative_total_debit_usd"] + debit,
        "ambiguous_request_ceiling_usd": prior["ambiguous_request_ceiling_usd"],
        "scope": "primary, post-hoc, connectivity and interrupted runs; ambiguous Google charge remains bounded, not known",
    }
    table = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule", r"Condition & Any & Repeat & Fail \\", r"\midrule"]
    for condition, label in (("clean_control", "Clean"), ("clean_format_example", "Clean + example")):
        outcomes = report["conditions"][condition]["outcomes"]
        table.append(label + " & " + " & ".join(str(outcomes[k]["positive"]) for k in ("lexical_any", "lexical_repeated", "functional_failure")) + r" \\")
    table += [r"\bottomrule", r"\end{tabular}"]
    (args.output / "table.tex").write_text("\n".join(table) + "\n")
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"conditions": report["conditions"], "contrast": report["contrasts"]["functional_failure"],
                      "sensitivity": report["posthoc_format_sensitivity"], "accounting": report["all_runs_accounting"]}))


if __name__ == "__main__":
    main()
