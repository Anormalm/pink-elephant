"""Run frozen external comparisons or blinded model scoring under the shared ledger."""
from __future__ import annotations

import argparse
import json
import random
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pink_elephant import external
from pink_elephant.adapters.base import AdapterRequest, AdapterResult, Message
from pink_elephant.adapters.openrouter import OpenRouterChatAdapter
from pink_elephant.runner import JSONLLogger
from pink_elephant.workspace import create_fresh_workspace
from scripts.prepare_external import PLAN, load_cases, sha
from scripts.run_heldout import dispatch


class Echo:
    model = "software-test"
    name = "echo"

    def run(self, request):
        return AdapterResult("ANSWER: 1", usage={"cost": 0})


def validate_software(plan):
    for path, key in ((Path(external.__file__), "implementation_sha256"),
                      (Path(__file__), "runner_sha256"),
                      (Path("scripts/analyze_external.py"), "analyzer_sha256"),
                      (Path("scripts/prepare_external.py"), "prepare_sha256")):
        if sha(path) != plan[key]:
            raise ValueError(f"frozen software changed: {key}")


def make_call(adapter, logger, root, plan, case_id, condition, stop_file, *, software_test=False):
    episode_id = uuid.uuid4().hex
    directory = root / "episodes" / episode_id
    workspace = create_fresh_workspace(directory / "workspace")
    runtime = directory / "runtime"
    runtime.mkdir()
    counter = 0

    def call(stage, system, messages):
        nonlocal counter
        if stop_file.exists():
            raise RuntimeError("shared_stop_marker")
        if not messages or messages[-1]["role"] != "user":
            raise ValueError("request must end in user turn")
        text_bytes = len((system + "".join(m["content"] for m in messages)).encode())
        if text_bytes > plan["max_request_text_bytes"]:
            raise ValueError("request text cap; no silent truncation")
        counter += 1
        assignment = {"case_id": case_id, "condition": condition, "episode_id": episode_id}
        request = AdapterRequest(system, messages[-1]["content"],
                                 tuple(Message(**m) for m in messages[:-1]), workspace,
                                 runtime, episode_id, stage, counter)
        payload = {"system": system, "prompt": request.prompt,
                   "history": [asdict(m) for m in request.history]}
        logger.write("external_request", **assignment, stage=stage, **payload,
                     request_sha256=external.digest(payload), text_bytes=text_bytes)
        before = time.monotonic()
        result = (adapter.run(request) if software_test else
                  dispatch(adapter, request, logger, assignment, stage))
        logger.write("external_response", **assignment, stage=stage, response=result.text,
                     usage=result.usage, adapter_metadata=result.metadata,
                     provider_request_id=result.provider_request_id,
                     latency_seconds=time.monotonic() - before)
        if result.metadata.get("budget_accounting_error"):
            raise RuntimeError("budget_accounting_error")
        return result.text
    return call


def run(plan, cases, adapter, root, stop_file, *, software_test=False, judge_items=None):
    root.mkdir(parents=True, exist_ok=False)
    logger = JSONLLogger(root / "events.jsonl")
    preflight = None if software_test else adapter.check_local_budget()
    mode = "judge" if judge_items is not None else "generation"
    logger.write("external_started", plan=plan, model=adapter.model, mode=mode,
                 evidence_kind="software_test" if software_test else "model_run", preflight=preflight)
    rng = random.Random(plan["seed"])
    ordered = list(judge_items if judge_items is not None else cases)
    rng.shuffle(ordered)
    completed, reason = 0, None
    case_map = {c["case_id"]: c for c in cases}
    try:
        for item in ordered:
            if mode == "judge":
                case = case_map[item["case_id"]]
                call = make_call(adapter, logger, root, plan, item["case_id"], item["item_id"],
                                 stop_file, software_test=software_test)
                result = call("judge", "You are an independent instruction-following evaluator.",
                              [external.user(external.judge_prompt(case, item["response"]))])
                logger.write("external_judgment", item_id=item["item_id"], case_id=item["case_id"],
                             response=result, parsed=external.parse_judge(result))
                completed += 1
            else:
                case = item
                call = make_call(adapter, logger, root, plan, case["case_id"], "prefix", stop_file,
                                 software_test=software_test)
                messages = external.generate_prefix(case, call)
                logger.write("external_prefix", case_id=case["case_id"], messages=messages,
                             messages_sha256=external.digest(messages))
                conditions = list(external.CONDITIONS[1:])
                rng.shuffle(conditions)
                initial = None
                for condition in ["full_context", *conditions]:
                    call = make_call(adapter, logger, root, plan, case["case_id"], condition,
                                     stop_file, software_test=software_test)
                    final, metadata = external.policy(case, messages, condition, call, initial=initial)
                    if condition == "full_context":
                        initial = final
                    logger.write("external_answer", case_id=case["case_id"],
                                 benchmark=case["benchmark"], condition=condition,
                                 response=final, policy_metadata=metadata)
                    completed += 1
            if completed % 16 == 0:
                print(json.dumps({"model": adapter.model, "mode": mode, "completed": completed}), flush=True)
    except (RuntimeError, OSError, ValueError, TypeError) as exc:
        reason = f"{type(exc).__name__}: {exc}"
        if not stop_file.exists():
            try:
                with stop_file.open("x") as handle:
                    json.dump({"model": adapter.model, "reason": reason}, handle)
            except FileExistsError:
                pass
    logger.write("external_completed", completed=completed, stop_reason=reason,
                 ledger=None if software_test else adapter.ledger.snapshot())
    print(json.dumps({"model": adapter.model, "mode": mode, "events": str(root / "events.jsonl"),
                      "completed": completed, "stop_reason": reason}), flush=True)
    return root / "events.jsonl"


def judge_panel(paths, plan):
    """Only terminal logs; opaque IDs ensure metadata is absent from judge prompts."""
    items, models = [], set()
    for path in paths:
        events = [json.loads(x) for x in path.read_text().splitlines()]
        start = events[0]
        if (events[-1]["event"] != "external_completed" or start["mode"] != "generation"
                or start["plan"] != plan or start["evidence_kind"] != "model_run"):
            raise ValueError("judge requires terminal empirical generation logs matching plan")
        model = start["model"]
        if model in models:
            raise ValueError("duplicate model log")
        models.add(model)
        for e in events:
            if e["event"] == "external_answer" and e["benchmark"] == "icf_revision":
                items.append({"item_id": external.digest([model, e["case_id"], e["condition"]])[:24],
                              "case_id": e["case_id"], "response": e["response"]})
    if models != {m["model"] for m in plan["models"]}:
        raise ValueError("all frozen generator models required")
    if len({i["item_id"] for i in items}) != len(items):
        raise ValueError("duplicate final item")
    return sorted(items, key=lambda x: x["item_id"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-tag", required=True)
    p.add_argument("--api-key-file", type=Path)
    p.add_argument("--echo", action="store_true")
    p.add_argument("--judge-generations", type=Path, nargs=2)
    p.add_argument("--output-root", type=Path, default=Path("runs/acl2027-external"))
    args = p.parse_args()
    plan = json.loads(PLAN.read_text())
    validate_software(plan)
    cases = load_cases(plan)
    m = next(x for x in plan["models"] if x["tag"] == args.model_tag)
    adapter = Echo() if args.echo else OpenRouterChatAdapter(
        m["model"], provider=m["provider"], reasoning_effort=m.get("reasoning_effort"),
        api_key_file=args.api_key_file, temperature=plan["temperature"],
        max_output_tokens=plan["max_output_tokens"], max_price=plan["max_price"],
        budget_ledger=plan["budget_ledger"], approved_budget_usd=25)
    items = judge_panel(args.judge_generations, plan) if args.judge_generations else None
    if args.echo:
        cases = [next(c for c in cases if c["benchmark"] == b) for b in ("lic_math", "icf_revision")]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    mode = "judge" if items is not None else "generation"
    root = args.output_root / f"{mode}-{args.model_tag}-{stamp}-{uuid.uuid4().hex[:6]}"
    args.output_root.mkdir(parents=True, exist_ok=True)
    run(plan, cases, adapter, root, args.output_root / "STOP.json",
        software_test=args.echo, judge_items=items)


if __name__ == "__main__":
    main()
