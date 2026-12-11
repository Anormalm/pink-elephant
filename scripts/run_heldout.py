"""Execute the frozen task-solving panel, using the original shared $25 ledger."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pink_elephant.adapters.base import AdapterRequest, AdapterResult
from pink_elephant.adapters.openrouter import OpenRouterChatAdapter
from pink_elephant.budget import BudgetError
from pink_elephant.heldout import (
    CONDITIONS,
    TWO_CALL,
    final_request,
    initial_request,
    load_frozen,
    measure,
)
from pink_elephant.runner import JSONLLogger
from pink_elephant.study import canonical
from pink_elephant.workspace import create_fresh_workspace


def dispatch(adapter, request, logger, assignment, stage):
    """Wait only for local reservation contention; never retry a paid request."""
    deadline = time.monotonic() + 130
    while True:
        try:
            return adapter.run(request)
        except BudgetError as exc:
            # This exact error originates before dispatch in BudgetLedger.reserve.
            if str(exc) != "shared budget cannot cover the next conservative reservation":
                raise
            snapshot = adapter.ledger.snapshot()
            if not snapshot["charges"].get("pending") or time.monotonic() >= deadline:
                raise
            logger.write("reservation_deferred", **assignment, stage=stage)
            time.sleep(1)


def run(plan, suite, adapter, root, stop_file, *, software_test=False):
    root.mkdir(parents=True, exist_ok=False)
    logger = JSONLLogger(root / "events.jsonl")
    cases = {c["case_id"]: c for c in suite["cases"]}
    blocks = sorted(cases)
    rng = random.Random(plan["seed"])
    rng.shuffle(blocks)
    assignments = []
    for case_id in blocks:
        conditions = list(CONDITIONS)
        rng.shuffle(conditions)
        assignments.extend({"episode_id": uuid.uuid4().hex, "case_id": case_id, "condition": c,
                            "planned_calls": 2 if c in TWO_CALL else 1} for c in conditions)
    preflight = None if software_test else adapter.check_local_budget()
    logger.write("heldout_started", assignments=assignments, plan=plan,
                 model=adapter.model, adapter=adapter.name,
                 evidence_kind="software_test" if software_test else "model_run",
                 preflight=preflight, runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    attempted = completed = 0
    stop_reason = None
    for assignment in assignments:
        if stop_file.exists():
            stop_reason = "shared_stop_marker"
            break
        case = cases[assignment["case_id"]]
        episode = root / "episodes" / assignment["episode_id"]
        workspace = create_fresh_workspace(episode / "workspace")
        runtime = episode / "runtime"
        runtime.mkdir()
        # No gold answers, credential files or neighboring workspaces are exposed.
        (workspace / "TASK.txt").write_text(case["spec"])
        logger.write("episode_started", **assignment)
        preparation = None
        for stage in range(1, assignment["planned_calls"] + 1):
            if stop_file.exists():
                stop_reason = "shared_stop_marker"
                break
            system, prompt, history = (initial_request(case, assignment["condition"]) if stage == 1
                                       else final_request(case, assignment["condition"], preparation))
            text_bytes = len((system + prompt + "".join(m.content for m in history)).encode())
            if text_bytes > plan["max_request_text_bytes"]:
                stop_reason = "request_text_cap"
                break
            request = AdapterRequest(system, prompt, history, workspace, runtime,
                                     assignment["episode_id"], f"stage-{stage}", stage)
            logger.write("heldout_request", **assignment, stage=stage, system=system, prompt=prompt,
                         history=[asdict(m) for m in history], text_bytes=text_bytes)
            attempted += 1
            started = time.monotonic()
            try:
                result = dispatch(adapter, request, logger, assignment, stage)
            except (RuntimeError, OSError, ValueError, TypeError) as exc:
                stop_reason = f"{type(exc).__name__}: {exc}"
                logger.write("heldout_request_failed", **assignment, stage=stage, error=stop_reason)
                break
            logger.write("heldout_response", **assignment, stage=stage, response=result.text,
                         usage=result.usage, adapter_metadata=result.metadata,
                         provider_request_id=result.provider_request_id,
                         latency_seconds=time.monotonic() - started)
            preparation = result.text
            if result.metadata.get("budget_accounting_error"):
                stop_reason = "budget_accounting_error"
                break
        if stop_reason:
            logger.write("episode_failed", **assignment, reason=stop_reason)
            if not stop_file.exists():
                try:
                    with stop_file.open("x") as handle:
                        json.dump({"model": adapter.model, "reason": stop_reason}, handle)
                except FileExistsError:
                    pass
            break
        logger.write("heldout_answer", **assignment, task_id=case["task_id"], family=case["family"],
                     target=case["target"], response=preparation, metrics=measure(preparation, case))
        completed += 1
        if completed % 24 == 0:
            # Progress is operational only; do not inspect behavioral outcomes mid-run.
            print(json.dumps({"model": adapter.model, "completed_episodes": completed,
                              "attempted_calls": attempted}), flush=True)
    logger.write("heldout_completed", attempted_calls=attempted, completed_episodes=completed,
                 assigned_episodes=len(assignments), stop_reason=stop_reason,
                 ledger=None if software_test else adapter.ledger.snapshot())
    print(json.dumps({"events": str(root / "events.jsonl"), "completed": completed,
                      "attempted_calls": attempted, "stop_reason": stop_reason}), flush=True)
    return root / "events.jsonl"


class Echo:
    name = "heldout_echo"
    model = "offline-software-test"

    def run(self, request):
        return AdapterResult(canonical({"result": {}, "artifact": "Offline test only."}), usage={"cost": 0})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", default="studies/acl2027-heldout-plan.json")
    parser.add_argument("--model-tag", required=True)
    parser.add_argument("--api-key-file", type=Path)
    parser.add_argument("--output-root", type=Path, default=Path("runs/acl2027-heldout"))
    parser.add_argument("--echo", action="store_true")
    args = parser.parse_args()
    plan, suite = load_frozen(args.plan)
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != plan["runner_sha256"]:
        raise ValueError("frozen runner changed; do not silently alter the experiment")
    model = next(m for m in plan["models"] if m["tag"] == args.model_tag)
    if args.echo:
        suite = {**suite, "cases": suite["cases"][:2]}
        adapter = Echo()
    else:
        adapter = OpenRouterChatAdapter(model["model"], provider=model["provider"],
            api_key_file=args.api_key_file, max_output_tokens=plan["max_output_tokens"],
            temperature=plan["temperature"], reasoning_effort=model.get("reasoning_effort"),
            budget_ledger=plan["budget_ledger"], approved_budget_usd=25)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = args.output_root / f"{args.model_tag}-{stamp}-{uuid.uuid4().hex[:6]}"
    args.output_root.mkdir(parents=True, exist_ok=True)
    run(plan, suite, adapter, root, args.output_root / "STOP.json", software_test=args.echo)


if __name__ == "__main__":
    main()
