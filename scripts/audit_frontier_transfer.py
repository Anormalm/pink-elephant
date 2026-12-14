"""Verify held-out response identity, allocation, prompt hashes, finals and charges offline."""

import argparse
import gzip
import json
import math
from collections import Counter
from pathlib import Path

from scripts.frontier_transfer import (
    ARMS,
    MANIFEST,
    MODELS,
    cases,
    digest,
    generate_prefix,
    math_score,
    policy,
    sha,
)


def audit(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as stream:
        events = list(map(json.loads, stream))
    items = {r["case_id"]: r for r in cases()}
    if (
        events[0]["manifest"] != sha(MANIFEST)
        or events[-1]["event"] != "terminal"
        or json.loads(MANIFEST.read_text()) != {k: digest(v) for k, v in items.items()}
    ):
        raise ValueError("not the frozen terminal study")
    calls, received, finals = {}, {}, {}
    for e in events:
        if e["event"] not in ("request", "response", "final"):
            continue
        model, cid, arm = e["model"], e["case"], e["arm"]
        if model not in MODELS or cid not in items or arm not in (*ARMS, "prefix"):
            raise ValueError("unassigned event")
        if e["event"] == "final":
            k = (model, cid, arm)
            if (
                k in finals
                or math_score(received[(*k, "answer")]["response"], items[cid]["gold"])
                != e["metrics"]
            ):
                raise ValueError("invalid score")
            finals[k] = e
            continue
        k = (model, cid, arm, e["stage"])
        if e["event"] == "request":
            if k in calls:
                raise ValueError("duplicate dispatch")
            calls[k] = e["prompt_hash"]
        else:
            if (
                k not in calls
                or k in received
                or e["served"] != model
                or e["provider"].lower() != MODELS[model][0]
            ):
                raise ValueError("invalid response identity")
            received[k] = e
    if events[-1]["halted"]:
        coverage = {}
        for model in MODELS:
            prefix = [e for (m, _, arm, _), e in received.items() if m == model and arm == "prefix"]
            ids = [{cid for m, cid, a in finals if m == model and a == arm} for arm in ARMS]
            coverage[model] = {
                "prefix_returned": len(prefix),
                "prefix_length": sum(e["finish"] == "length" for e in prefix),
                "prefix_null": sum(e["response"] is None for e in prefix),
                "full_finals": len(ids[0]), "rebuild_finals": len(ids[1]),
                "paired_tasks": len(ids[0] & ids[1]),
            }
        return {
            "status": "halted",
            "requests": len(calls),
            "observed": len(finals),
            "assigned": 220,
            "coverage": coverage,
            "ledger": events[-1]["ledger"],
        }
    used = set()
    for model, (provider, pin, pout) in MODELS.items():
        for cid, r in items.items():

            def callback(arm, model=model, cid=cid, provider=provider, pin=pin, pout=pout):
                def replay(stage, system, msgs):
                    k = (model, cid, arm, stage)
                    cap = 192 if arm == "prefix" else 384 if stage == "answer" else 256
                    payload = {
                        "model": model,
                        "messages": [{"role": "system", "content": system}, *msgs],
                        "max_tokens": cap,
                        "reasoning": {"effort": "low"},
                        "provider": {
                            "only": [provider],
                            "require_parameters": True,
                            "allow_fallbacks": False,
                            "max_price": {"prompt": pin, "completion": pout, "request": 0},
                        },
                    }
                    if k in used or digest(payload) != calls[k]:
                        raise ValueError("prompt replay mismatch")
                    used.add(k)
                    return received[k]["response"]

                return replay

            prefix = generate_prefix(r, callback("prefix"))
            for arm in ARMS:
                text, meta = policy(r, prefix, arm, callback(arm))
                if (
                    meta != finals[model, cid, arm]["meta"]
                    or text != received[model, cid, arm, "answer"]["response"]
                ):
                    raise ValueError("final replay mismatch")
    if used != set(calls) or used != set(received) or len(finals) != 220 or len(used) != 862:
        raise ValueError("unexpected coverage")
    ledger = events[-1]["ledger"]
    charge = sum(
        e["usage"]["cost"]
        + (
            e["usage"]["cost_details"]["upstream_inference_cost"]
            if e["usage"].get("is_byok")
            else 0
        )
        for e in received.values()
    )
    if (
        set(ledger["charges"]) != {"settled"}
        or not math.isclose(charge, ledger["charges"]["settled"]["debit_usd"])
        or charge > 15
    ):
        raise ValueError("unreconciled cost")
    return {
        "status": "complete",
        "requests": len(used),
        "observed": len(finals),
        "assigned": 220,
        "cost_usd": round(charge, 8),
        "fallbacks": dict(
            Counter(m for (m, _, _), e in finals.items() if "fallback" in e["meta"])
        ),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    print(json.dumps(audit(p.parse_args().trace), indent=2))
