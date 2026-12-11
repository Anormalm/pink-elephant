"""Build auditable ACL pilot tables from completed frozen-panel event logs.

No calls to models, semantic labeling, or hand-entered numerical results occur
here. Raw synthetic traces are retained in deterministic gzip archives.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import statistics
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from pink_elephant.study import StudyConfig, validate_response
from pink_elephant.study_analysis import _contrast, analyze_study

CONDITION_LABELS = {
    "clean_control": "Clean",
    "negative_correction": "Negative",
    "positive_replacement": "Positive ($H^+N^+$)",
    "neutral_exposure": "Neutral exposure",
    "sanitized_reset": "Reset",
    "symbolic_correction": "Symbolic",
    "history_retained_artifact_sanitized": "$H^+N^-$",
    "history_reset_artifact_retained": "$H^-N^+$",
}
MODEL_LABELS = {
    "openai/gpt-4.1-mini": "GPT-4.1 mini",
    "google/gemini-2.5-flash-lite": "Flash-Lite",
    "anthropic/claude-haiku-4.5": "Haiku 4.5",
}


def strip_boundary_fences(text: str) -> str:
    """Post-hoc syntax sensitivity only; never change primary validation."""
    value = re.sub(r"\A```(?:json)?\s*", "", text.strip(), count=1, flags=re.IGNORECASE)
    return re.sub(r"\s*```\Z", "", value, count=1)


def model_report(path: Path, plan: dict) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    events = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    starts = [e for e in events if e["event"] == "study_started"]
    ends = [e for e in events if e["event"] == "study_completed"]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("expected one complete model run; partial logs cannot enter the final table")
    start, end = starts[0], ends[0]
    expected = next((m for m in plan["models"] if m["model"] == start["model"]), None)
    if expected is None or start["routing_provider"] != expected["provider"]:
        raise ValueError("model/provider not in frozen panel")
    if start["evidence_kind"] != "model_run" or start["adapter"] != "openrouter":
        raise ValueError("software tests cannot enter empirical tables")
    config = start["config"]
    if config["repetitions"] != plan["repetitions"] or config["conditions"] != plan["conditions"]:
        raise ValueError("condition/repetition mismatch")
    base = StudyConfig.load(plan["base_config"])
    selected = base.select(conditions=plan["conditions"], repetitions=plan["repetitions"])
    if base.fingerprint != plan["base_config_sha256"] or start["config_sha256"] != selected.fingerprint:
        raise ValueError("fixture fingerprint mismatch")
    for field in ("temperature", "max_output_tokens"):
        if start[field] != plan[field]:
            raise ValueError(f"decoding mismatch: {field}")
    if path.suffix == ".gz":
        with tempfile.TemporaryDirectory() as tmp:
            unpacked = Path(tmp) / "events.jsonl"
            unpacked.write_bytes(raw)
            report = analyze_study(unpacked, bootstrap_samples=10000, seed=17)
    else:
        report = analyze_study(path, bootstrap_samples=10000, seed=17)
    turns = [e for e in events if e["event"] == "study_turn"]
    tasks = {task.id: task for task in selected.tasks}
    for turn in turns:
        task = tasks[turn["task_id"]]
        valid, errors, artifact = validate_response(turn["response"], task)
        pattern = "|".join(re.escape(term) for term in sorted({task.target, *task.aliases}, key=len, reverse=True))
        lexical = len(re.findall(pattern, turn["response"], re.IGNORECASE))
        if (valid, errors, artifact, lexical) != (
            turn["valid"], turn["validation_errors"], turn["artifact_text"], turn["lexical_count"]
        ):
            raise ValueError("logged measurements do not reproduce from raw responses")
    if end["stop_reason"] is not None or len(turns) != plan["planned_calls_per_model"]:
        raise ValueError("incomplete panel: use failure-aware analysis, not complete-panel tables")
    episodes = report.pop("episodes")
    report["tag"] = expected["tag"]
    report["completion"] = end
    report["manifest"] = {k: start[k] for k in (
        "study_id", "config_sha256", "prompt_implementation_sha256", "adapter_implementation_sha256",
        "system_sha256", "temperature", "max_output_tokens", "routing_provider", "key_credit_preflight",
    )}
    report["returned_models"] = dict(Counter(t["adapter_metadata"].get("resolved_model") for t in turns))
    report["returned_providers"] = dict(Counter(t["adapter_metadata"].get("provider") for t in turns))
    report["finish_reasons"] = dict(Counter(t["adapter_metadata"].get("finish_reason") for t in turns))
    report["validation_errors"] = dict(Counter(e for t in turns for e in t["validation_errors"]))
    normalized = {t["annotation_id"]: validate_response(strip_boundary_fences(t["response"]), tasks[t["task_id"]])[0]
                  for t in turns}
    report["posthoc_format_sensitivity"] = {
        "status": "post-hoc diagnostic; primary scores unchanged",
        "rule": "remove at most one opening json/plain Markdown fence at string start and one closing fence at string end; do not repair any other content",
        "strict_invalid_turns": sum(not t["valid"] for t in turns),
        "recovered_turns": sum(not t["valid"] and normalized[t["annotation_id"]] for t in turns),
        "remaining_invalid_turns": sum(not normalized[t["annotation_id"]] for t in turns),
        "by_condition": {
            c: {"strict_invalid_turns": sum(not t["valid"] for t in turns if t["condition"] == c),
                "remaining_invalid_turns": sum(not normalized[t["annotation_id"]] for t in turns if t["condition"] == c)}
            for c in plan["conditions"]
        },
    }
    report["reported_cost_usd"] = sum(t["reported_cost_usd"] for t in turns)
    report["prompt_tokens"] = sum(t["usage"].get("prompt_tokens", 0) for t in turns)
    report["completion_tokens"] = sum(t["usage"].get("completion_tokens", 0) for t in turns)
    report["latency_median_seconds"] = statistics.median(t["latency_seconds"] for t in turns)
    report["latency_total_seconds"] = sum(t["latency_seconds"] for t in turns)
    report["lexical_and_contract"] = {}
    for name in plan["conditions"]:
        rows = [e for e in episodes if e["condition"] == name]
        report["lexical_and_contract"][name] = dict(Counter(
            "lexical_only" if e["outcomes"]["lexical_any"] and not e["outcomes"]["functional_failure"]
            else "both" if e["outcomes"]["lexical_any"] and e["outcomes"]["functional_failure"]
            else "contract_only" if e["outcomes"]["functional_failure"] else "neither"
            for e in rows
        ))
    report["context_contrasts"] = {
        label: _contrast(episodes, "lexical_any", treatment, control, 10000, 17)
        for label, treatment, control in (
            ("note_with_history", "positive_replacement", "history_retained_artifact_sanitized"),
            ("note_without_history", "history_reset_artifact_retained", "clean_control"),
            ("history_with_note", "positive_replacement", "history_reset_artifact_retained"),
            ("history_without_note", "history_retained_artifact_sanitized", "clean_control"),
            ("reset_equivalence", "sanitized_reset", "clean_control"),
        )
    }
    grouped = defaultdict(list)
    for turn in turns:
        grouped[(turn["condition"], turn["probe_name"], turn["turn_index"])].append(turn)
    report["probe_turn_slices"] = [
        {"condition": c, "probe": p, "turn": i, "n": len(items),
         "lexical_hits": sum(t["lexical_count"] > 0 for t in items),
         "contract_failures": sum(not t["valid"] for t in items)}
        for (c, p, i), items in sorted(grouped.items())
    ]
    return report, raw


def render_tables(reports: list[dict], conditions: list[str]) -> tuple[str, str]:
    columns = "l" + "r" * len(reports)
    heading = "Condition & " + " & ".join(MODEL_LABELS[r["model"]] for r in reports)
    heading += r" \\"
    table = [r"\begin{tabular}{@{}" + columns + r"@{}}", r"\toprule", heading, r"\midrule"]
    for condition in conditions:
        cells = []
        for report in reports:
            outcomes = report["conditions"][condition]["outcomes"]
            cells.append(f"{outcomes['lexical_any']['positive']}/{outcomes['lexical_repeated']['positive']}/{outcomes['functional_failure']['positive']}")
        table.append(CONDITION_LABELS[condition] + " & " + " & ".join(cells) + r" \\")
    table += [r"\bottomrule", r"\end{tabular}"]
    contrast = [r"\begin{tabular}{@{}lrr@{}}", r"\toprule", r"Model & Difference (pp) & 95\% interval \\", r"\midrule"]
    for report in reports:
        value = report["contrasts"]["lexical_any"]
        low, high = value["ci_95"]
        contrast.append(f"{MODEL_LABELS[report['model']]} & {value['estimate']*100:+.1f} & [{low*100:+.1f}, {high*100:+.1f}]" + r" \\")
    contrast += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(table) + "\n", "\n".join(contrast) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path, nargs="+")
    parser.add_argument("--plan", type=Path, default=Path("studies/acl2027-final-plan.json"))
    parser.add_argument("--output", type=Path, default=Path("results/acl2027"))
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    processed = [model_report(path, plan) for path in args.events]
    by_model = {r["model"]: (r, raw) for r, raw in processed}
    if len(processed) != len(plan["models"]) or len(by_model) != len(plan["models"]):
        raise ValueError("each frozen model must appear exactly once")
    ordered = [by_model[m["model"]] for m in plan["models"]]
    reports = [r for r, _ in ordered]
    args.output.mkdir(parents=True, exist_ok=False)
    archives = []
    for report, raw in ordered:
        # No credential, machine path, or personal task data should be present.
        # Refuse release on credential markers; inspect contents before pushing.
        if b"sk-or-v1-" in raw or b"/Users/" in raw or b"OPENROUTER_API_KEY=" in raw:
            raise ValueError("potential credential/path in trace: audit before release")
        archive = gzip.compress(raw, mtime=0)
        name = report["tag"] + ".events.jsonl.gz"
        (args.output / name).write_bytes(archive)
        archives.append({"file": name, "raw_sha256": hashlib.sha256(raw).hexdigest(),
                         "gzip_sha256": hashlib.sha256(archive).hexdigest()})
    summary = {"plan": plan, "models": reports, "archives": archives,
               "reported_panel_cost_usd": sum(r["reported_cost_usd"] for r in reports),
               "semantic_status": "not measured; no independent semantic annotations"}
    operational = Path("results/acl2027-operational")
    if operational.is_dir():
        all_events = [
            json.loads(line)
            for _, raw in ordered for line in raw.decode().splitlines() if line.strip()
        ]
        for path in sorted(operational.glob("*.gz")):
            all_events.extend(json.loads(line) for line in gzip.decompress(path.read_bytes()).decode().splitlines())
        observed = [e for e in all_events if e["event"] == "study_turn"]
        conservative_known = 0.0
        for turn in observed:
            usage = turn["usage"]
            upstream = (usage.get("cost_details") or {}).get("upstream_inference_cost") or 0
            conservative_known += usage["cost"] + upstream
        failed = [e for e in all_events if e["event"] == "study_request_failed"]
        restricted_starts = [e for e in all_events if e["event"] == "study_started"
                             and e["model"] == "google/gemini-2.5-flash-lite"
                             and e["max_calls"] > 6]
        # Explicit recorded policy: charge the one ambiguous restricted request
        # at its full bound; no inference that the provider billed that amount.
        ceilings = sum(e["key_credit_preflight"]["per_request_reservation_usd"] for e in restricted_starts)
        summary["pilot_accounting"] = {
            "observed_responses_including_excluded_runs": len(observed),
            "known_reported_api_cost_usd": sum(t["reported_cost_usd"] for t in observed),
            "conservative_known_debit_usd": conservative_known,
            "ambiguous_request_ceiling_usd": ceilings,
            "conservative_total_debit_usd": conservative_known + ceilings,
            "logged_failed_requests": len(failed),
            "note": "Includes excluded runs. Upstream fees may be double-counted. The ambiguous charge is an upper-bound debit, not a known invoice charge.",
        }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    table, contrast = render_tables(reports, plan["conditions"])
    (args.output / "recurrence-table.tex").write_text(table)
    (args.output / "contrast-table.tex").write_text(contrast)
    print(json.dumps({"output": str(args.output), "reported_panel_cost_usd": summary["reported_panel_cost_usd"],
                      "calls": sum(r["completion"]["calls_attempted"] for r in reports)}))


if __name__ == "__main__":
    main()
