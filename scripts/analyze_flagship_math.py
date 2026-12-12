"""Audit a terminal flagship replication. No inference; never fill missing finals."""
import argparse
import gzip
import json
import random
from collections import Counter
from pathlib import Path

from pink_elephant.external import digest, generate_prefix, math_score, policy
from scripts.flagship_math_replication import ARMS, MODEL
from scripts.prepare_external import PLAN, load_cases


def read_events(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return [json.loads(line) for line in raw.splitlines()]


def analyze(path):
    events = read_events(path)
    start, end = events[0], events[-1]
    if start["event"] != "start" or end["event"] != "terminal":
        raise ValueError("requires a terminal panel")
    cases = {c["case_id"]: c for c in load_cases(json.loads(PLAN.read_text())) if c["benchmark"] == "lic_math"}
    if set(start["cases"]) != set(cases) or len(start["cases"]) != 48 or tuple(start["arms"]) != ARMS:
        raise ValueError("unexpected task allocation")
    responses, finals = {}, {}
    requests = {}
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
            requests[k] = e
        else:
            if k not in requests or k in responses or e["model"] != MODEL or e["provider"].lower() != "openai":
                raise ValueError("identity or request mismatch")
            responses[k] = e
    if not end["halted"] and (len(finals) != 144 or len(requests) != len(responses)):
        raise ValueError("incomplete successful panel")
    if not end["halted"]:
        consumed = set()
        def replay(task, arm):
            def call(stage, system, messages):
                k = task, arm, stage
                cap = 512 if arm == "prefix" else 1536 if stage == "answer" else 768
                payload = {"model": MODEL, "messages": [{"role": "system", "content": system}, *messages],
                           "max_tokens": cap, "reasoning": {"effort": "low"}, "stream": False,
                           "provider": {"only": ["openai"], "allow_fallbacks": False,
                                        "require_parameters": True,
                                        "max_price": {"prompt": 8, "completion": 40, "request": 0}}}
                if digest(payload) != requests[k]["prompt_hash"] or k in consumed:
                    raise ValueError("request replay mismatch")
                consumed.add(k)
                return responses[k]["response"]
            return call
        for t, case in cases.items():
            prefix = generate_prefix(case, replay(t, "prefix"))
            for arm in ARMS:
                text, meta = policy(case, prefix, arm, replay(t, arm))
                if meta != finals[t, arm]["metadata"] or text != responses[t, arm, "answer"]["response"]:
                    raise ValueError("returned policy differs from replay")
        if consumed != set(responses):
            raise ValueError("unconsumed response")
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
                                   "extractor_disagreements": sum(e["metrics"][metrics[0]] != e["metrics"][metrics[1]]
                                                                  for e in rows),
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
    parser.add_argument("--export", type=Path, help="new release directory; omit provider request IDs")
    args = parser.parse_args()
    report = analyze(args.events)
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
        public = read_events(args.events)
        for e in public:
            e.pop("response_id", None)
        archive = args.export / "events.jsonl.gz"
        archive.write_bytes(gzip.compress("".join(json.dumps(e)+"\n" for e in public).encode(), mtime=0))
        if analyze(archive) != report:
            raise ValueError("release does not reproduce")
        (args.export / "summary.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
