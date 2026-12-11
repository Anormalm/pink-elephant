"""Freeze public-data IDs before inference; never reuse upstream model outputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import urllib.request
from pathlib import Path

from pink_elephant import external
from pink_elephant.budget import BudgetLedger

SOURCES = {
    "lic_math": {"repository": "https://github.com/microsoft/lost_in_conversation",
                 "commit": "c865793fe34a929d316119b0451d01bd9183bcfd",
                 "file": "data/sharded_instructions_600.json", "license": "MIT"},
    "icf_revision": {"repository": "https://github.com/qianyuli123/ICF-Bench",
                     "commit": "ac8149951516cf5770d78edaacc3435bb089417c",
                     "file": "subtask_revision/subtask_revision.json",
                     "license": "no license file found; raw data and source prompts not redistributed"},
}
PLAN = Path("studies/acl2027-external-plan.json")
CACHE = Path("runs/external-source-cache")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_sources(root):
    data, metadata = {}, {}
    for name, source in SOURCES.items():
        path = root / source["repository"].split("/")[-1] / source["file"]
        data[name] = json.loads(path.read_text())
        metadata[name] = {**source, "sha256": sha(path)}
    return data, metadata


def select(data):
    cases, excluded = [], {}
    for name, n in (("lic_math", 48), ("icf_revision", 24)):
        records = data[name]
        if name == "lic_math":
            records = [r for r in records if r["task"] == "math"]
        pool = [external.source_case(name, r) for r in records]
        eligible = [c for c in pool if len("".join(c["turns"]).encode()) <= 12000]
        if len({c["case_id"] for c in eligible}) != len(eligible):
            raise ValueError("duplicate source IDs")
        excluded[name] = {"source_records": len(records), "eligible": len(eligible),
                          "excluded_input_over_12000_bytes": len(pool) - len(eligible)}
        selected = random.Random(20261212).sample(sorted(eligible, key=lambda c: c["case_id"]), n)
        cases.extend(selected)
    return sorted(cases, key=lambda c: c["case_id"]), excluded


def load_cases(plan, cache=CACHE):
    cases = []
    for name, source in plan["sources"].items():
        path = cache / f"{name}.json"
        if sha(path) != source["sha256"]:
            raise ValueError("source bytes do not match frozen hash")
        wanted = {x["case_id"]: x for x in plan["cases"] if x["benchmark"] == name}
        for record in json.loads(path.read_text()):
            if name == "lic_math" and record["task"] != "math":
                continue
            case = external.source_case(name, record)
            if case["case_id"] in wanted:
                if external.digest(case) != wanted[case["case_id"]]["sha256"]:
                    raise ValueError("case does not match frozen allowlisted data")
                cases.append(case)
    if len(cases) != len(plan["cases"]):
        raise ValueError("missing source cases")
    return sorted(cases, key=lambda c: c["case_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        plan = json.loads(PLAN.read_text())
        CACHE.mkdir(parents=True, exist_ok=True)
        for name, source in plan["sources"].items():
            path = CACHE / f"{name}.json"
            if not path.exists():
                url = (source["repository"].replace("github.com", "raw.githubusercontent.com")
                       + "/" + source["commit"] + "/" + source["file"])
                raw = urllib.request.urlopen(url, timeout=60).read()
                if hashlib.sha256(raw).hexdigest() != source["sha256"]:
                    raise ValueError("downloaded source hash mismatch")
                with path.open("xb") as handle:
                    handle.write(raw)
        print(json.dumps({"verified_cases": len(load_cases(plan))}))
        return
    if PLAN.exists() or args.source_root is None:
        raise ValueError("freeze requires source root and a new plan; use --fetch for reproduction")
    data, sources = read_sources(args.source_root)
    cases, exclusions = select(data)
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, source in sources.items():
        original = args.source_root / source["repository"].split("/")[-1] / source["file"]
        with (CACHE / f"{name}.json").open("xb") as handle:
            handle.write(original.read_bytes())
    plan = {
        "study": "external public-data replay; complete bounded algorithm instantiations",
        "frozen_on": "2026-12-11", "seed": 20261212, "sources": sources,
        "sampling": exclusions,
        "cases": [{"case_id": c["case_id"], "benchmark": c["benchmark"],
                   "sha256": external.digest(c), "prefix_calls": len(c["turns"]) - 1,
                   **({"gold": c["gold"]} if "gold" in c else {})} for c in cases],
        "conditions": list(external.CONDITIONS), "max_refinements": 4,
        "models": [
            {"tag": "openai", "model": "openai/gpt-4.1-mini", "provider": "openai"},
            {"tag": "deepseek", "model": "deepseek/deepseek-v4-flash",
             "provider": "deepinfra/fp8", "reasoning_effort": "none"},
        ],
        "temperature": 0.2, "max_output_tokens": 2048, "max_request_text_bytes": 120000,
        "max_price": {"prompt": 0.5, "completion": 2.0, "request": 0.0},
        "budget_ledger": "runs/acl2027-pilot-budget.sqlite", "total_cap_usd_all_stages": 25,
        "ledger_before_external": BudgetLedger("runs/acl2027-pilot-budget.sqlite", 25).snapshot(),
        "budget_policy": "unchanged shared $25 ledger; stricter request-enforced price caps; doubled full-context reservations; no paid retries, no fallbacks; halt on first external failure",
        "primary": "spec_rebuild minus ac3_reset, ANSWER-marker math accuracy on all 48 assigned LiC tasks, separately by model",
        "secondary": "spec_rebuild minus ac3_rewrite/self_refine/full_context/faithful_summary; all methods vs full_context; last-number diagnostic; per-model ICF rubric success from each judge separately",
        "statistics": "10000 paired task bootstrap draws seed17 per benchmark/model; marginal exploratory 95% intervals; all assigned denominator; missing endpoints unknown with bounds; no outcome-driven exclusions or expansions",
        "prefixes": "same generated prefix per case/model for every policy; raw shards in source order, no user simulator or error-based selection; ICF old answer generated once, no cached upstream answers; no distractor insertion because source answer.py reads absent insert_conv rather than conversation",
        "baseline_fidelity": "AC3 Appendix C prompts1,2,4 adapted typography/empty memory only, complete Reset and Rewrite final-turn algorithms with issue gate and verified-work retention; deterministic reset serialization reimplemented because official template/code not linked. Self-Refine Algorithm1 zero-shot feedback/refine x4 with history and self-stop, not original Codex PAL few-shot math implementation. No optional cross-task memory, Gated-Reset turn-floor experiment, training baselines, or full-paper reproduction.",
        "controls": "AO keeps user messages; original_task is benchmark fully specified question/new instruction, an information-design oracle not a deployable policy; summary/rebuild both retain latest user message as AC3 does",
        "compute": "not matched calls: complete methods have different costs; Self-Refine shares full_context initial sample and reports standalone cost including it; prefix cost common to replay arms; no free intermediate-answer oracle selection",
        "judges": "both generator configurations independently judge all 384 ICF finals with IDs/model/condition hidden; rubric-aligned final-answer-only success, not official conditional ICF metric; frozen nonblind judge models, no humans; report disagreement and both rates, never adjudicate by model vote",
        "publication": "upstream raw ICF input text stays local; public audit contains source IDs/hashes and model outputs, request hashes rather than raw prompts; published scores are subset/protocol results, not leaderboard reproductions",
        "stop": "single fixed panel; no behavioral outcome inspection until both generation runs and both judge runs are terminal; no extra experiments based on results",
        "implementation_sha256": sha(Path(external.__file__)),
        "runner_sha256": sha(Path("scripts/run_external.py")),
        "analyzer_sha256": sha(Path("scripts/analyze_external.py")),
        "prepare_sha256": sha(Path(__file__)),
    }
    with PLAN.open("x") as handle:
        json.dump(plan, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"plan": str(PLAN), "tasks": len(cases), "finals": len(cases) * 8 * 2,
                      "maximum_generation_calls": 2 * (sum(c["prefix_calls"] for c in plan["cases"]) + len(cases) * 22),
                      "maximum_judge_calls": 24 * 8 * 2 * 2}))


if __name__ == "__main__":
    main()
