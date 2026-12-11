"""Reproduce frozen held-out outcomes, paired estimates, and accounting offline."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from pink_elephant.heldout import (
    CONDITIONS,
    TWO_CALL,
    final_request,
    initial_request,
    load_frozen,
    measure,
)

LABELS = {
    "clean_plain": "Clean / plain", "clean_json": "Clean / JSON",
    "exposed_plain": "Exposed / plain", "exposed_json": "Exposed / JSON",
    "reset_json": "Reset / JSON", "faithful_summary": "Faithful summary",
    "spec_rebuild": "Spec rebuild", "full_history_refine": "History + refine",
}
MODEL_LABELS = {"openai": "GPT-4.1 mini", "anthropic": "Haiku 4.5", "deepseek": "DeepSeek V4 Flash"}
OUTCOMES = ("strict_success", "normalized_success", "strict_schema", "normalized_schema", "result_correct", "lexical_hit")


def known_cost(usage):
    value = usage.get("cost")
    return float(value) if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def observed_finals(events, assignments, cases):
    """Keep a returned final even if its cost-accounting check stopped execution.

    A first-stage summary/draft is never promoted to the missing second stage.
    read_run validates the underlying requests/responses before using this helper.
    """
    answers = {e["episode_id"]: e for e in events if e["event"] == "heldout_answer"}
    responses = {(e["episode_id"], e["stage"]): e for e in events if e["event"] == "heldout_response"}
    for assignment in assignments:
        identifier = assignment["episode_id"]
        final = responses.get((identifier, assignment["planned_calls"]))
        if identifier not in answers and final is not None:
            answers[identifier] = {**final, "metrics": measure(final["response"], cases[assignment["case_id"]]),
                                   "recovered_returned_final": True}
    return answers


def rate(values):
    n = len(values)
    positive = sum(v is True for v in values)
    unknown = sum(v is None for v in values)
    return {"assigned": n, "positive": positive, "negative": n - positive - unknown, "unknown": unknown,
            "rate": positive / n if n and not unknown else None,
            "bounds": [positive / n, (positive + unknown) / n] if n else [None, None]}


def percentile(values, p):
    ordered = sorted(values)
    index = (len(ordered) - 1) * p
    lo, hi = int(index), min(int(index) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


def paired(rows, weights, outcome, *, samples=10000, seed=17):
    """Case-aligned linear contrast; target variants averaged within base tasks."""
    cells = {(r["case_id"], r["condition"]): r for r in rows}
    cases = {r["case_id"]: r for r in rows}
    task_values, task_bounds = defaultdict(list), defaultdict(list)
    families = {}
    for case_id, row in cases.items():
        lo = hi = 0.0
        for condition, weight in weights.items():
            if (case_id, condition) not in cells:
                raise ValueError("missing assigned contrast cell; supply an explicit unknown row")
            value = cells[case_id, condition]["metrics"][outcome]
            if value is None:
                lo += min(0, weight)
                hi += max(0, weight)
            else:
                lo += weight * int(value)
                hi += weight * int(value)
        task = row["task_id"]
        task_bounds[task].append((lo, hi))
        task_values[task].append(lo if lo == hi else None)
        families[task] = row["family"]
    task_means = {t: sum(v) / len(v) if all(x is not None for x in v) else None for t, v in task_values.items()}
    n = len(task_means)
    if not n:
        raise ValueError("empty contrast")
    bounds = [sum(sum(v[i] for v in pairs) / len(pairs) for pairs in task_bounds.values()) / n for i in (0, 1)]
    estimate = sum(task_means.values()) / n if all(v is not None for v in task_means.values()) else None
    family_tasks = {f: sorted(t for t in task_means if families[t] == f) for f in sorted(set(families.values()))}
    interval = None
    if estimate is not None:
        rng = random.Random(seed)
        draws = []
        for _ in range(samples):
            draw = [task_means[t] for tasks in family_tasks.values() for t in rng.choices(tasks, k=len(tasks))]
            draws.append(sum(draw) / n)
        interval = [percentile(draws, .025), percentile(draws, .975)]
    def mean(tasks):
        values = [task_means[t] for t in tasks]
        return sum(values) / len(values) if values and all(v is not None for v in values) else None
    return {"weights": weights, "outcome": outcome, "base_tasks": n, "estimate": estimate,
            "bounds": bounds, "ci_95": interval, "bootstrap_samples": samples, "seed": seed,
            "method": "paired task bootstrap stratified within fixed families; two targets averaged; marginal exploratory intervals",
            "family_estimates": {f: mean(tasks) for f, tasks in family_tasks.items()},
            "leave_one_family_out": {f: mean([t for t in task_means if families[t] != f]) for f in family_tasks},
            "task_differences": task_means}


def read_run(path, plan, suite):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    events = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    starts = [e for e in events if e["event"] == "heldout_started"]
    ends = [e for e in events if e["event"] == "heldout_completed"]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("requires one terminal model log; do not analyze active runs")
    start, end = starts[0], ends[0]
    if start["evidence_kind"] != "model_run":
        raise ValueError("software tests are not empirical evidence")
    model = next(m for m in plan["models"] if m["model"] == start["model"])
    if start["plan"] != plan or start["runner_sha256"] != plan["runner_sha256"]:
        raise ValueError("run does not match the frozen plan/runner")
    cases = {c["case_id"]: c for c in suite["cases"]}
    assignments = {a["episode_id"]: a for a in start["assignments"]}
    keys = [(a["case_id"], a["condition"]) for a in assignments.values()]
    if len(assignments) != len(start["assignments"]) or len(keys) != len(set(keys)) or set(keys) != {(c, p) for c in cases for p in CONDITIONS}:
        raise ValueError("missing or duplicate planned assignments")
    if any(a["planned_calls"] != (2 if a["condition"] in TWO_CALL else 1) for a in assignments.values()):
        raise ValueError("wrong assigned stage budget")
    requests, responses, answers = {}, {}, {}
    for event in events:
        kind = event["event"]
        if kind not in {"heldout_request", "heldout_response", "heldout_answer"}:
            continue
        assignment = assignments[event["episode_id"]]
        if any(event[k] != assignment[k] for k in ("case_id", "condition", "planned_calls")):
            raise ValueError("assignment metadata mismatch")
        expected_calls = 2 if assignment["condition"] in TWO_CALL else 1
        if assignment["planned_calls"] != expected_calls:
            raise ValueError("wrong stage budget")
        case = cases[assignment["case_id"]]
        if kind == "heldout_answer":
            key = event["episode_id"]
            if key in answers:
                raise ValueError("duplicate final answer")
            final = responses.get((key, expected_calls))
            if final is None or final["response"] != event["response"]:
                raise ValueError("selected final is not the assigned final stage")
            if event["metrics"] != measure(event["response"], case):
                raise ValueError("raw metrics do not reproduce")
            answers[key] = event
            continue
        key = (event["episode_id"], event["stage"])
        if not 1 <= event["stage"] <= expected_calls:
            raise ValueError("unexpected stage")
        if kind == "heldout_request":
            if key in requests:
                raise ValueError("duplicate request")
            s, p, h = (initial_request(case, assignment["condition"]) if event["stage"] == 1 else
                       final_request(case, assignment["condition"], responses[(key[0], 1)]["response"]))
            if (event["system"], event["prompt"], event["history"]) != (s, p, [asdict(m) for m in h]):
                raise ValueError("model-visible context does not reproduce")
            requests[key] = event
        else:
            if key in responses or key not in requests:
                raise ValueError("unrequested or duplicate response")
            metadata = event["adapter_metadata"]
            if (metadata["requested_model"] != model["model"]
                or metadata["routing"]["only"] != [model["provider"]] or metadata["routing"]["allow_fallbacks"]
                or metadata["reasoning_effort"] != model.get("reasoning_effort")
                or metadata["temperature"] != plan["temperature"] or metadata["max_output_tokens"] != plan["max_output_tokens"]):
                raise ValueError("routing or decoding mismatch")
            responses[key] = event
    if len(answers) != end["completed_episodes"] or len(requests) != end["attempted_calls"]:
        raise ValueError("terminal counts do not reproduce")
    if end["stop_reason"] is None and len(answers) != len(assignments):
        raise ValueError("unreported missing finals")
    answers = observed_finals(events, list(assignments.values()), cases)
    rows = []
    for identifier, a in assignments.items():
        c = cases[a["case_id"]]
        answer = answers.get(identifier)
        rows.append({"episode_id": identifier, "case_id": c["case_id"], "task_id": c["task_id"],
                     "family": c["family"], "condition": a["condition"], "target": c["target"],
                     "observed": answer is not None,
                     "recovered_returned_final": bool(answer and answer.get("recovered_returned_final")),
                     "metrics": answer["metrics"] if answer else {k: None for k in OUTCOMES}})
    by_condition = {}
    for condition in CONDITIONS:
        group = [r for r in rows if r["condition"] == condition]
        calls = [r for r in responses.values() if r["condition"] == condition]
        by_condition[condition] = {
            "assigned": len(group), "observed": sum(r["observed"] for r in group), "calls": len(calls),
            "outcomes": {k: rate([r["metrics"][k] for r in group]) for k in OUTCOMES},
            "reported_cost_usd": sum(known_cost(r["usage"]) or 0 for r in calls),
            "responses_with_unknown_cost": sum(known_cost(r["usage"]) is None for r in calls),
            "prompt_tokens": sum(r["usage"].get("prompt_tokens") or 0 for r in calls),
            "completion_tokens": sum(r["usage"].get("completion_tokens") or 0 for r in calls),
            "total_latency_seconds": sum(r["latency_seconds"] for r in calls),
            "stage_finish_reasons": {str(stage): dict(Counter(r["adapter_metadata"]["finish_reason"] for r in calls if r["stage"] == stage))
                                     for stage in (1, 2) if any(r["stage"] == stage for r in calls)},
        }
    contrasts = {}
    for a, b, outcome in [plan["primary_contrast"], *plan["secondary_contrasts"]]:
        contrasts[f"{a}-minus-{b}:{outcome}"] = paired(rows, {a: 1, b: -1}, outcome)
    contrasts["format_by_contamination_interaction:strict_success"] = paired(
        rows, {"exposed_json": 1, "exposed_plain": -1, "clean_json": -1, "clean_plain": 1}, "strict_success")
    by_family = {f: {c: {o: rate([r["metrics"][o] for r in rows if r["family"] == f and r["condition"] == c])
                        for o in OUTCOMES} for c in CONDITIONS} for f in sorted({r["family"] for r in rows})}
    report = {"tag": model["tag"], "model": model["model"], "provider": model["provider"],
              "raw_sha256": hashlib.sha256(raw).hexdigest(), "terminal": end,
              "conditions": by_condition, "contrasts": contrasts, "families": by_family,
              "finish_reasons": dict(Counter(e["adapter_metadata"]["finish_reason"] for e in responses.values())),
              "returned_models": dict(Counter(e["adapter_metadata"]["resolved_model"] for e in responses.values())),
              "returned_providers": dict(Counter(e["adapter_metadata"].get("provider") for e in responses.values())),
              "reported_cost_usd": sum(c["reported_cost_usd"] for c in by_condition.values()),
              "responses_with_unknown_cost": sum(c["responses_with_unknown_cost"] for c in by_condition.values()),
              "conservative_known_debit_usd": sum((known_cost(e["usage"]) or 0) + ((e["usage"].get("cost_details") or {}).get("upstream_inference_cost") or 0) for e in responses.values()),
              "rows": rows}
    return report, raw


def tables(reports):
    table = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
             r"Condition (calls) & GPT & Haiku & DeepSeek \\", r"\midrule"]
    for c in CONDITIONS:
        values = []
        for report in reports:
            d = report["conditions"][c]
            cell = "/".join(str(d["outcomes"][o]["positive"]) for o in ("strict_success", "normalized_success", "lexical_hit"))
            if d["observed"] != d["assigned"]:
                cell += f" ({d['assigned'] - d['observed']}?)"
            values.append(cell)
        table.append(f"{LABELS[c]} ({2 if c in TWO_CALL else 1}) & " + " & ".join(values) + r" \\")
    table += [r"\bottomrule", r"\end{tabular}"]
    contrast = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
                r"Contrast & GPT & Haiku & DeepSeek \\", r"\midrule"]
    for label, key in (
        ("Example format", "exposed_json-minus-exposed_plain:strict_success"),
        ("Reset vs. exposed", "reset_json-minus-exposed_json:strict_success"),
        ("Rebuild vs. summary", "spec_rebuild-minus-faithful_summary:strict_success"),
        ("Rebuild vs. refine", "spec_rebuild-minus-full_history_refine:strict_success"),
    ):
        cells = []
        for report in reports:
            d = report["contrasts"][key]
            cells.append("unknown" if d["estimate"] is None else
                         f"{100*d['estimate']:+.1f} [{100*d['ci_95'][0]:+.1f},{100*d['ci_95'][1]:+.1f}]")
        contrast.append(label + " & " + " & ".join(cells) + r" \\")
    contrast += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(table) + "\n", "\n".join(contrast) + "\n"


def cost_table(reports):
    rows = [r"\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
            r"Model & Arm & Calls & Input tokens & Output tokens & Reported \$ & Mean sec/call \\", r"\midrule"]
    for report in reports:
        for condition in CONDITIONS:
            d = report["conditions"][condition]
            latency = d["total_latency_seconds"] / d["calls"] if d["calls"] else None
            latency_text = f"{latency:.2f}" if latency is not None else "--"
            cost = f"{d['reported_cost_usd']:.5f}" + ("+?" if d["responses_with_unknown_cost"] else "")
            short_model = {"openai": "GPT", "anthropic": "Haiku", "deepseek": "DeepSeek"}[report["tag"]]
            rows.append(f"{short_model} & {LABELS[condition]} & {d['calls']} & "
                        f"{d['prompt_tokens']:,} & {d['completion_tokens']:,} & {cost} & {latency_text}" + r" \\")
        rows.append(r"\midrule")
    rows[-1] = r"\bottomrule"
    return "\n".join([*rows, r"\end{tabular}"]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", nargs="+", type=Path)
    parser.add_argument("--plan", default="studies/acl2027-heldout-plan.json")
    parser.add_argument("--output", type=Path, default=Path("results/acl2027-heldout"))
    args = parser.parse_args()
    plan, suite = load_frozen(args.plan)
    processed = [read_run(p, plan, suite) for p in args.events]
    by_tag = {r["tag"]: (r, raw) for r, raw in processed}
    if len(processed) != len(plan["models"]) or len(by_tag) != len(plan["models"]):
        raise ValueError("one terminal log for every frozen model is required")
    ordered = [by_tag[m["tag"]] for m in plan["models"]]
    reports = [r for r, _ in ordered]
    terminal = max((r["terminal"] for r in reports), key=lambda e: e["timestamp"])
    prior = json.loads(Path("results/acl2027-format-ablation/summary.json").read_text())["all_runs_accounting"]
    accounting = {
        "new_observed_responses": sum(sum(r["finish_reasons"].values()) for r in reports),
        "new_reported_cost_usd": sum(r["reported_cost_usd"] for r in reports),
        "new_responses_with_unknown_cost": sum(r["responses_with_unknown_cost"] for r in reports),
        "total_known_reported_cost_usd": prior["known_reported_api_cost_usd"] + sum(r["reported_cost_usd"] for r in reports),
        "total_conservative_ledger_debit_usd": sum(g["debit_usd"] for g in terminal["ledger"]["charges"].values()),
        "ledger_snapshot": terminal["ledger"], "original_total_cap_usd": 25,
        "note": "Known charges are not a final invoice audit. Ledger includes old ambiguous ceiling, doubled upstream fees, and any outstanding reservations.",
    }
    args.output.mkdir(parents=True, exist_ok=False)
    for report, raw in ordered:
        if b"sk-or-v1-" in raw or b"/Users/" in raw:
            raise ValueError("potential private material in release")
        (args.output / f"{report['tag']}.events.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    summary = {"plan": plan, "analysis_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "models": reports, "accounting": accounting,
               "semantic_status": "not measured; independent human ratings remain required"}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    table, contrast = tables(reports)
    (args.output / "outcomes.tex").write_text(table)
    (args.output / "contrasts.tex").write_text(contrast)
    (args.output / "costs.tex").write_text(cost_table(reports))
    print(json.dumps({"output": str(args.output), "accounting": accounting,
                      "final_answers": {r["tag"]: sum(row["observed"] for row in r["rows"]) for r in reports}}))


if __name__ == "__main__":
    main()
