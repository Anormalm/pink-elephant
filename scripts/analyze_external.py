"""Offline replay audit, public evidence export and paired external-task analysis."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from pink_elephant import external
from scripts.analyze_heldout import known_cost, paired, rate
from scripts.prepare_external import PLAN, load_cases

LABELS = {"full_context": "Full context", "assistant_omission": "Assistant omission",
          "original_task": "Original task", "spec_rebuild": "Spec rebuild",
          "faithful_summary": "Faithful summary", "ac3_reset": "AC3 Reset",
          "ac3_rewrite": "AC3 Rewrite", "self_refine": "Self-Refine (4)"}


def read_events(path, plan):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    events = [json.loads(x) for x in raw.decode().splitlines()]
    if (not events or events[0].get("event") != "external_started"
            or events[-1].get("event") != "external_completed"
            or sum(e["event"] == "external_started" for e in events) != 1
            or sum(e["event"] == "external_completed" for e in events) != 1):
        raise ValueError("only one terminal run can be analyzed")
    if events[0]["evidence_kind"] != "model_run" or events[0]["plan"] != plan:
        raise ValueError("software test or mismatched plan is not empirical evidence")
    if events[0]["model"] not in {m["model"] for m in plan["models"]}:
        raise ValueError("unexpected model")
    return events


def request_payload(system, messages):
    return {"system": system, "prompt": messages[-1]["content"], "history": messages[:-1]}


class Replay:
    def __init__(self, events, plan):
        self.events = events
        self.plan = plan
        self.used = set()
        self.requests, self.responses = {}, {}
        self.response_rows = []
        for e in events:
            if e["event"] not in {"external_request", "external_response"}:
                continue
            key = (e["case_id"], e["condition"], e["stage"])
            target = self.requests if e["event"] == "external_request" else self.responses
            if key in target:
                raise ValueError("duplicate request/response stage")
            target[key] = e
            if e["event"] == "external_response":
                meta = e["adapter_metadata"]
                if (meta.get("requested_model") != events[0]["model"]
                        or meta.get("temperature") != plan["temperature"]
                        or meta.get("max_output_tokens") != plan["max_output_tokens"]
                        or meta.get("routing", {}).get("max_price") != plan["max_price"]
                        or meta.get("routing", {}).get("allow_fallbacks") is not False):
                    raise ValueError("unexpected dispatch configuration")
                model = next(m for m in plan["models"] if m["model"] == events[0]["model"])
                if (meta["routing"].get("only") != [model["provider"]]
                        or meta.get("reasoning_effort") != model.get("reasoning_effort")):
                    raise ValueError("provider/reasoning mismatch")
                self.response_rows.append(e)

    def callback(self, case_id, condition):
        def call(stage, system, messages):
            key = case_id, condition, stage
            if key not in self.requests or key not in self.responses:
                raise LookupError("missing empirical stage")
            payload = request_payload(system, messages)
            if external.digest(payload) != self.requests[key]["request_sha256"]:
                raise ValueError("request differs from frozen algorithm replay")
            if "system" in self.requests[key] and any(self.requests[key][k] != v for k, v in payload.items()):
                raise ValueError("raw request disagrees with its hash")
            self.used.add(key)
            return self.responses[key]["response"]
        return call


def audit_generation(events, plan, cases):
    replay = Replay(events, plan)
    answers, prefixes = {}, {}
    for e in events:
        if e["event"] == "external_answer":
            key = e["case_id"], e["condition"]
            if key in answers:
                raise ValueError("duplicate final")
            answers[key] = e
        if e["event"] == "external_prefix":
            if e["case_id"] in prefixes:
                raise ValueError("duplicate prefix")
            prefixes[e["case_id"]] = e
    allowed = {(c["case_id"], arm) for c in cases for arm in external.CONDITIONS}
    if set(answers) - allowed:
        raise ValueError("unassigned output")
    rows = []
    for c in cases:
        messages = None
        try:
            messages = external.generate_prefix(c, replay.callback(c["case_id"], "prefix"))
        except LookupError:
            pass
        if c["case_id"] in prefixes and (
            messages is None or external.digest(messages) != prefixes[c["case_id"]]["messages_sha256"]
        ):
            raise ValueError("prefix mismatch")
        for arm in external.CONDITIONS:
            answer = answers.get((c["case_id"], arm))
            if answer is not None:
                if messages is None:
                    raise ValueError("final without complete prefix")
                initial = answers.get((c["case_id"], "full_context"), {}).get("response")
                final, meta = external.policy(c, messages, arm, replay.callback(c["case_id"], arm), initial=initial)
                if final != answer["response"] or meta != answer["policy_metadata"]:
                    raise ValueError("final is not the frozen policy's returned answer")
            metrics = (external.math_score(answer["response"], c["gold"])
                       if answer is not None and c["benchmark"] == "lic_math" else {})
            if c["benchmark"] == "lic_math" and answer is None:
                metrics = {k: None for k in ("answer_marker_correct", "answer_marker_present", "last_number_correct")}
            rows.append({"case_id": c["case_id"], "task_id": c["case_id"], "family": c["benchmark"],
                         "benchmark": c["benchmark"], "condition": arm, "observed": answer is not None,
                         "response_sha256": external.digest(answer["response"]) if answer else None,
                         "policy_metadata": answer["policy_metadata"] if answer else {}, "metrics": metrics})
    if events[-1]["stop_reason"] is None and (
        len(answers) != len(allowed) or replay.used != set(replay.responses)
        or set(replay.requests) != set(replay.responses)
    ):
        raise ValueError("successful run has missing/unconsumed stages")
    return rows, answers, replay


def audit_judge(events, plan, cases, item_map):
    replay = Replay(events, plan)
    cases = {c["case_id"]: c for c in cases}
    results = {}
    for e in events:
        if e["event"] != "external_judgment":
            continue
        item_id = e["item_id"]
        if item_id in results or item_id not in item_map:
            raise ValueError("duplicate or unassigned judge output")
        item = item_map[item_id]
        if e["case_id"] != item["case_id"]:
            raise ValueError("judge case mismatch")
        response = replay.callback(e["case_id"], item_id)("judge",
            "You are an independent instruction-following evaluator.",
            [external.user(external.judge_prompt(cases[e["case_id"]], item["response"]))])
        if response != e["response"] or external.parse_judge(response) != e["parsed"]:
            raise ValueError("judge response/parser mismatch")
        results[item_id] = e["parsed"]
    if events[-1]["stop_reason"] is None and (
        set(results) != set(item_map) or replay.used != set(replay.responses)
        or set(replay.requests) != set(replay.responses)
    ):
        raise ValueError("successful judge run has missing/unconsumed items")
    return results, replay


def cost_summary(replay):
    groups = defaultdict(list)
    for e in replay.response_rows:
        groups[e["condition"] if replay.events[0]["mode"] == "generation" else "judge"].append(e)
    result = {}
    for arm, rows in sorted(groups.items()):
        costs = [known_cost(e["usage"]) for e in rows]
        result[arm] = {"calls": len(rows), "reported_usd": sum(costs) if all(c is not None for c in costs) else None,
                       "unknown_cost_calls": sum(c is None for c in costs),
                       "input_tokens": sum(e["usage"].get("prompt_tokens", 0) for e in rows),
                       "output_tokens": sum(e["usage"].get("completion_tokens", 0) for e in rows),
                       "latency_seconds": sum(e["latency_seconds"] for e in rows),
                       "finish_reasons": dict(Counter(e["adapter_metadata"].get("finish_reason") for e in rows))}
    if "self_refine" in result:
        result["self_refine"]["standalone_calls_including_initial"] = result["self_refine"]["calls"] + result["full_context"]["calls"]
        result["self_refine"]["standalone_reported_usd_including_initial"] = (
            result["self_refine"]["reported_usd"] + result["full_context"]["reported_usd"]
            if result["self_refine"]["reported_usd"] is not None and result["full_context"]["reported_usd"] is not None else None)
    return result


def public_events(events, cases):
    icf = {c["case_id"] for c in cases if c["benchmark"] == "icf_revision"}
    result = []
    for e in events:
        row = dict(e)
        if row.get("case_id") in icf:
            if row["event"] == "external_request":
                for k in ("system", "prompt", "history"):
                    row.pop(k, None)
            if row["event"] == "external_prefix":
                row.pop("messages", None)
        result.append(row)
    return result


def analyze(paths, plan, cases):
    logs, rows_by_model, maps, accounting = {}, {}, {}, {}
    for path in paths:
        events = read_events(path, plan)
        key = events[0]["mode"], events[0]["model"]
        if key in logs:
            raise ValueError("duplicate model/mode log")
        logs[key] = events
    models = [m["model"] for m in plan["models"]]
    if set(logs) != {(mode, m) for mode in ("generation", "judge") for m in models}:
        raise ValueError("all four terminal logs required before outcomes")
    for model in models:
        rows, answers, replay = audit_generation(logs["generation", model], plan, cases)
        rows_by_model[model] = rows
        accounting[f"generation:{model}"] = cost_summary(replay)
        for (case_id, arm), answer in answers.items():
            if answer["benchmark"] == "icf_revision":
                item_id = external.digest([model, case_id, arm])[:24]
                maps[item_id] = {"model": model, "case_id": case_id, "condition": arm,
                                 "response": answer["response"]}
    judges = {}
    for model in models:
        judges[model], replay = audit_judge(logs["judge", model], plan, cases, maps)
        accounting[f"judge:{model}"] = cost_summary(replay)
    aggregates, contrasts = {}, []
    for model, rows in rows_by_model.items():
        for row in rows:
            if row["benchmark"] == "icf_revision":
                item_id = external.digest([model, row["case_id"], row["condition"]])[:24]
                for judge in models:
                    parsed = judges[judge].get(item_id)
                    row["metrics"][f"revision_success:{judge}"] = parsed["revision_success"] if parsed else None
        for benchmark in ("lic_math", "icf_revision"):
            panel = [r for r in rows if r["benchmark"] == benchmark]
            metrics = list(panel[0]["metrics"])
            for arm in external.CONDITIONS:
                selected = [r for r in panel if r["condition"] == arm]
                aggregates[f"{model}:{benchmark}:{arm}"] = {
                    "observed": sum(r["observed"] for r in selected),
                    **{k: rate([r["metrics"][k] for r in selected]) for k in metrics},
                    "policy_metadata": dict(Counter(json.dumps(r["policy_metadata"], sort_keys=True) for r in selected))}
            for other in ("ac3_reset", "ac3_rewrite", "self_refine", "full_context", "faithful_summary"):
                for metric in metrics:
                    contrasts.append({"model": model, "benchmark": benchmark, "comparison": f"spec_rebuild - {other}",
                                      **paired(panel, {"spec_rebuild": 1, other: -1}, metric)})
            for arm in external.CONDITIONS[1:]:
                for metric in metrics:
                    contrasts.append({"model": model, "benchmark": benchmark, "comparison": f"{arm} - full_context",
                                      **paired(panel, {arm: 1, "full_context": -1}, metric)})
    agreement = Counter()
    for item_id in maps:
        a, b = (judges[m].get(item_id) for m in models)
        if a is None or b is None:
            agreement["unknown"] += 1
        else:
            agreement["agree" if a["revision_success"] == b["revision_success"] else "disagree"] += 1
    return {"plan_sha256": external.digest(plan), "aggregates": aggregates, "contrasts": contrasts,
            "rows": rows_by_model, "accounting": accounting, "judge_success_agreement": dict(agreement),
            "terminal_status": {f"{mode}:{model}": log[-1] for (mode, model), log in sorted(logs.items())}}, logs


def table(summary, plan):
    models = [m["model"] for m in plan["models"]]
    lines = [r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
             r"& \multicolumn{2}{c}{LiC math /48} & \multicolumn{4}{c}{ICF revision /24} \\",
             r"Policy & GPT & DS & G/G & G/D & D/G & D/D \\", r"\midrule"]
    def cell(model, benchmark, arm, metric):
        r = summary["aggregates"][f"{model}:{benchmark}:{arm}"][metric]
        return str(r["positive"]) if not r["unknown"] else f"{r['positive']}+?{r['unknown']}"
    for arm in external.CONDITIONS:
        cells = [cell(m, "lic_math", arm, "answer_marker_correct") for m in models]
        cells += [cell(m, "icf_revision", arm, f"revision_success:{j}") for m in models for j in models]
        lines.append(LABELS[arm] + " & " + " & ".join(cells) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}"]) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("logs", type=Path, nargs=4)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    plan = json.loads(PLAN.read_text())
    cases = load_cases(plan)
    summary, logs = analyze(args.logs, plan, cases)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (args.output / "outcomes.tex").write_text(table(summary, plan))
    tags = {m["model"]: m["tag"] for m in plan["models"]}
    for (mode, model), events in logs.items():
        public = public_events(events, cases)
        raw = "".join(json.dumps(e, sort_keys=True) + "\n" for e in public).encode()
        (args.output / f"{mode}-{tags[model]}.events.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    print(json.dumps({"output": str(args.output), "judgment_agreement": summary["judge_success_agreement"],
                      "summary_sha256": hashlib.sha256((args.output / "summary.json").read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
