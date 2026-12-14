"""Frozen held-out transfer: direct OpenAI and Anthropic, no retry or substitution."""
import argparse
import gzip
import json
import math
import random
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pink_elephant.adapters.openrouter import read_key_file
from pink_elephant.budget import BudgetLedger
from pink_elephant.external import digest, generate_prefix, math_score, policy, source_case
from scripts.prepare_external import CACHE, PLAN, sha

MODELS = {"openai/gpt-6.3-astra": ("openai", 8, 40), "anthropic/claude-opus-5.5": ("anthropic", 4, 20)}
ARMS = ("full_context", "spec_rebuild")
ROOT = Path("runs/frontier-transfer-dec14")
MANIFEST = Path("studies/frontier-transfer-dec14.json")


def cases():
    plan = json.loads(PLAN.read_text())
    path = CACHE / "lic_math.json"
    assert sha(path) == plan["sources"]["lic_math"]["sha256"]
    old = {c["case_id"] for c in plan["cases"] if c["benchmark"] == "lic_math"}
    rows = [source_case("lic_math", r) for r in json.loads(path.read_text()) if r["task"] == "math"]
    new = sorted((r for r in rows if r["case_id"] not in old and
                  len("".join(r["turns"]).encode()) <= 12000), key=lambda r: r["case_id"])
    assert len(old) == 48 and len(new) == len({r["case_id"] for r in new}) == 55
    assert sum(len(r["turns"])-1 for r in new) == 266
    return new


def run(keyfile, *, rows=None, root=ROOT, manifest=MANIFEST, budget=None, caps=None,
        allowance=650000, tolerate_empty=False):
    rows = cases() if rows is None else rows
    assert {r["case_id"]: digest(r) for r in rows} == json.loads(manifest.read_text())
    key = read_key_file(keyfile)
    root.mkdir(exist_ok=False)
    ledger = BudgetLedger(budget or root/"budget.sqlite", 15)
    lock, stop = threading.Lock(), threading.Event()
    inputs = dict.fromkeys(MODELS, allowance)
    random.Random(17).shuffle(rows)
    with (root/"events.jsonl").open("x", buffering=1) as out:
        def emit(**e):
            with lock:
                out.write(json.dumps(e)+"\n")

        def episode(job):
            model, r = job
            provider, pin, pout = MODELS[model]
            cid = r["case_id"]
            def callback(arm):
                def call(stage, system, msgs):
                    seq = [{"role": "system", "content": system}, *msgs]
                    bound = 256 + sum(32+len(m["content"].encode()) for m in seq)
                    cap = 192 if arm == "prefix" else 384 if stage == "answer" else 256
                    if caps:
                        cap = caps[model][0 if arm == "prefix" else 2 if stage == "answer" else 1]
                    with lock:
                        if stop.is_set() or bound > min(inputs[model], 16000):
                            raise RuntimeError("halt or input allowance")
                        inputs[model] -= bound
                    payload = {"model": model, "messages": seq, "max_tokens": cap,
                               "reasoning": {"effort": "low"}, "provider": {"only": [provider],
                               "require_parameters": True, "allow_fallbacks": False,
                               "max_price": {"prompt": pin, "completion": pout, "request": 0}}}
                    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
                        data=json.dumps(payload).encode(), headers={"Authorization": "Bearer "+key,
                        "Content-Type": "application/json"})
                    token = ledger.reserve(2*(bound*pin+cap*pout)/1e6, model)
                    emit(event="request", model=model, case=cid, arm=arm, stage=stage, prompt_hash=digest(payload))
                    try:
                        with urllib.request.urlopen(req, timeout=120) as resp:
                            data = json.load(resp)
                        usage = data["usage"]
                        actual = usage["cost"] + (usage["cost_details"]["upstream_inference_cost"]
                                                  if usage.get("is_byok") else 0)
                        if not math.isfinite(actual) or actual < 0:
                            raise ValueError("invalid cost")
                    except Exception:
                        stop.set()
                        ledger.settle(token, None)
                        raise
                    ledger.settle(token, actual)
                    choice = data["choices"][0]
                    text = choice["message"]["content"]
                    emit(event="response", model=model, case=cid, arm=arm, stage=stage,
                         served=data["model"], provider=data["provider"], response=text,
                         usage=usage, finish=choice.get("finish_reason"))
                    if (data["model"] != model or data["provider"].lower() != provider
                            or usage["prompt_tokens"] > bound):
                        raise ValueError("route, usage, or text mismatch")
                    if tolerate_empty and (text is None or text == ""):
                        raise MissingTurn
                    if not isinstance(text, str):
                        raise TypeError("invalid response")
                    with lock:
                        inputs[model] += bound - usage["prompt_tokens"]
                    return text
                return call
            try:
                prefix = generate_prefix(r, callback("prefix"))
                arms = list(ARMS)
                random.Random(cid).shuffle(arms)
                for arm in arms:
                    text, meta = policy(r, prefix, arm, callback(arm))
                    emit(event="final", model=model, case=cid, arm=arm, metrics=math_score(text, r["gold"]), meta=meta)
            except MissingTurn:
                emit(event="missing_episode", model=model, case=cid)
            except Exception as exc:
                stop.set()
                emit(event="halt", model=model, case=cid, reason=type(exc).__name__, status=getattr(exc,"code",None))
                raise
        emit(event="start", manifest=sha(manifest), models=list(MODELS), cap_usd=15,
             caps=caps, ledger_before=ledger.snapshot())
        try:
            for m in MODELS:
                episode((m, rows[0]))
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(episode, ((m,r) for r in rows[1:] for m in MODELS)))
        finally:
            emit(event="terminal", halted=stop.is_set(), ledger=ledger.snapshot())


class MissingTurn(Exception):
    """Unusable turn; do not retry or invent an answer."""


def analyze(path):
    from collections import Counter
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as f:
        events = [json.loads(s) for s in f]
    assert events[-1]["event"] == "terminal"
    print(events[-1])
    for model in MODELS:
        finals = [e for e in events if e["event"] == "final" and e["model"] == model]
        res = [e for e in events if e["event"] == "response" and e["model"] == model]
        print(model, "finish by stage", Counter((e["stage"].split("-")[0],e["finish"]) for e in res))
        diff = {}
        for arm in ARMS:
            f = [e for e in finals if e["arm"] == arm]
            m = [e["metrics"] for e in f]
            print(arm,len(m),[sum(x[k] for x in m) for k in ("answer_marker_correct","last_number_correct")])
            diff[arm] = {e["case"]: int(e["metrics"]["answer_marker_correct"])-int(e["metrics"]["last_number_correct"]) for e in f}
        if all(len(d)==55 for d in diff.values()):
            values = [diff[ARMS[1]][t]-diff[ARMS[0]][t] for t in sorted(diff[ARMS[0]])]
            rng = random.Random(17)
            boot = sorted(sum(rng.choices(values,k=55)) for _ in range(10000))
            print("interaction pp, paired interval", [round(v*100/55,2) for v in (sum(values),boot[249],boot[9749])])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--freeze",action="store_true")
    g.add_argument("--key-file",type=Path)
    g.add_argument("--analyze",type=Path)
    a = p.parse_args()
    if a.freeze:
        with MANIFEST.open("x") as f:
            json.dump({r["case_id"]: digest(r) for r in cases()}, f, indent=2)
            f.write("\n")
    elif a.analyze:
        analyze(a.analyze)
    else:
        run(a.key_file)
