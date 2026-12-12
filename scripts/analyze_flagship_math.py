"""Audit a terminal flagship replication. No inference; never fill missing finals."""
import argparse
import json
import random
from collections import Counter
from pathlib import Path

from pink_elephant.external import math_score
from scripts.flagship_math_replication import ARMS, MODEL
from scripts.prepare_external import PLAN, load_cases


def analyze(path):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    start, end = events[0], events[-1]
    if start["event"] != "start" or end["event"] != "terminal":
        raise ValueError("requires a terminal panel")
    cases = {c["case_id"]: c for c in load_cases(json.loads(PLAN.read_text())) if c["benchmark"] == "lic_math"}
    if set(start["cases"]) != set(cases) or len(start["cases"]) != 48 or tuple(start["arms"]) != ARMS:
        raise ValueError("unexpected task allocation")
    responses, finals = {}, {}
    requests = set()
    for e in events:
        if e["event"] not in {"request", "response", "final"}:
            continue
        task, arm = e["case"], e["arm"]
        if task not in cases or arm not in (*ARMS, "prefix"):
            raise ValueError("outside allocation")
        if e["event"] == "final":
            answer = responses[task, arm, "answer"]["response"]
            if (task, arm) in finals or math_score(answer, cases[task]["gold"]) != e["metrics"]:
                raise ValueError("invalid or duplicate final")
            finals[task, arm] = e
            continue
        k = task, arm, e["stage"]
        if e["event"] == "request":
            if k in requests:
                raise ValueError("duplicate dispatch")
            requests.add(k)
        else:
            if k not in requests or k in responses or e["model"] != MODEL or e["provider"].lower() != "openai":
                raise ValueError("identity or request mismatch")
            responses[k] = e
    if not end["halted"] and (len(finals) != 144 or len(requests) != len(responses)):
        raise ValueError("incomplete successful panel")
    result = {"model": MODEL, "assigned": 144, "observed": len(finals), "halted": end["halted"],
              "requests": len(requests), "responses": len(responses), "ledger": end["ledger"],
              "reported_usd": sum(e["usage"]["cost"] for e in responses.values()),
              "finish_reasons_by_stage": {}, "policies": {}}
    for (_, _, stage), e in responses.items():
        bucket = result["finish_reasons_by_stage"].setdefault(stage.split("-")[0], Counter())
        bucket[e["finish"]] += 1
    metrics = ("answer_marker_correct", "last_number_correct")
    for arm in ARMS:
        rows = [e for (_, a), e in finals.items() if a == arm]
        result["policies"][arm] = {"assigned": 48, "observed": len(rows),
                                   **{k: sum(e["metrics"][k] for e in rows) for k in metrics},
                                   "fallback": sum("fallback" in e["metadata"] for e in rows)}
    if len(finals) == 144:
        result["paired_contrasts_pp"] = {}
        for comp in ("full_context", "ac3_reset"):
            diffs = [[int(finals[t, "spec_rebuild"]["metrics"][k]) - int(finals[t, comp]["metrics"][k])
                      for t in sorted(cases)] for k in metrics]
            for label, values in zip((*metrics, "marker_minus_last"), [*diffs, [a-b for a, b in zip(*diffs)]]):
                rng = random.Random(17)
                boot = sorted(sum(rng.choices(values, k=48)) for _ in range(10000))
                result["paired_contrasts_pp"][comp+":"+label] = [
                    v*100/48 for v in (sum(values), boot[249], boot[9749])]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.events), indent=2))
