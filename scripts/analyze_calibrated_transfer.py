"""Validate complete or missing calibrated episodes and reproduce the paired result."""
import argparse
import gzip
import json
import math
import random
from collections import Counter
from pathlib import Path

from scripts.calibrated_transfer import FROZEN
from scripts.frontier_transfer import (
    ARMS,
    MODELS,
    cases,
    digest,
    generate_prefix,
    math_score,
    policy,
    sha,
)


class Missing(Exception):
    pass


class Undispatched(Exception):
    pass


def analyze(path):
    with (gzip.open if path.suffix == ".gz" else open)(path,"rt") as f:
        events = [json.loads(line) for line in f]
    ids = json.loads(FROZEN.read_text())
    settings = json.loads(FROZEN.with_suffix(".settings.json").read_text())
    n = len(ids)
    rows = {r["case_id"]: r for r in cases() if r["case_id"] in ids}
    start,end = events[0],events[-1]
    if (ids!={k:digest(v) for k,v in rows.items()} or start["manifest"]!=sha(FROZEN)
            or start["caps"]!=settings["caps"] or end["event"]!="terminal"):
        raise ValueError("incomplete run or wrong allocation")
    req, resp, finals, missing = {}, {}, {}, set()
    for e in events[1:-1]:
        base=e["model"],e["case"]
        if base[0] not in MODELS or base[1] not in rows:
            raise ValueError("unassigned")
        if e["event"]=="halt" and end["halted"]:
            continue
        if e["event"]=="missing_episode":
            if base in missing:
                raise ValueError("duplicate missing")
            missing.add(base)
            continue
        k=(*base,e["arm"])
        if e["event"]=="final":
            if k in finals:
                raise ValueError("duplicate final")
            finals[k]=e
            continue
        k=(*k,e["stage"])
        if e["event"]=="request" and k not in req:
            req[k]=e["prompt_hash"]
        elif e["event"]=="response" and k in req and k not in resp:
            if e["served"]!=base[0] or e["provider"].lower()!=MODELS[base[0]][0]:
                raise ValueError("wrong model or provider")
            resp[k]=e
        else:
            raise ValueError("unexpected event")
    used,verified,unavailable=set(),set(),set()
    def replay_model(model,cid):
        r=rows[cid]
        provider,pin,pout=MODELS[model]
        def callback(arm):
            def replay(stage,system,msgs):
                k=model,cid,arm,stage
                cap=start["caps"][model][0 if arm=="prefix" else 2 if stage=="answer" else 1]
                payload={"model":model,"messages":[{"role":"system","content":system},*msgs],
                         "max_tokens":cap,"reasoning":{"effort":"low"},"provider":{"only":[provider],
                         "require_parameters":True,"allow_fallbacks":False,
                         "max_price":{"prompt":pin,"completion":pout,"request":0}}}
                if k not in req and end["halted"]:
                    raise Undispatched
                if k in used or req[k]!=digest(payload):
                    raise ValueError("prompt mismatch")
                used.add(k)
                if not resp[k]["response"]:
                    raise Missing
                return resp[k]["response"]
            return replay
        try:
            prefix=generate_prefix(r,callback("prefix"))
            arms=list(ARMS)
            random.Random(cid).shuffle(arms)
            for arm in arms:
                answer,meta=policy(r,prefix,arm,callback(arm))
                k=model,cid,arm
                if math_score(answer,r["gold"])!=finals[k]["metrics"] or meta!=finals[k]["meta"]:
                    raise ValueError("final mismatch")
                verified.add(k)
        except Missing:
            unavailable.add((model,cid))
        except Undispatched:
            pass
    for model in MODELS:
        for cid in ids:
            replay_model(model,cid)
    if used!=set(req) or used!=set(resp) or verified!=set(finals) or unavailable!=missing:
        raise ValueError("event coverage mismatch")
    cost=sum(e["usage"]["cost"]+(e["usage"]["cost_details"]["upstream_inference_cost"]
             if e["usage"].get("is_byok") else 0) for e in resp.values())
    settled=end["ledger"]["charges"]["settled"]["debit_usd"]
    if not math.isclose(start["ledger_before"]["charges"]["settled"]["debit_usd"]+cost,settled) or settled>15:
        raise ValueError("cost mismatch")
    info={"halted":end["halted"],"assigned":n*4,"observed":len(finals),"calls":len(used),"study_usd":round(cost,8),
          "all_stages_usd":round(settled,8),"models":{}}
    for model in MODELS:
        d={}
        for arm in ARMS:
            fs=[e for (m,_,a),e in finals.items() if (m,a)==(model,arm)]
            d[arm]={"n":len(fs),"marker":sum(x["metrics"]["answer_marker_correct"] for x in fs),
                    "last":sum(x["metrics"]["last_number_correct"] for x in fs),
                    "discordant":sum(x["metrics"]["last_number_correct"]!=x["metrics"]["answer_marker_correct"] for x in fs),
                    "fallbacks":sum("fallback" in x["meta"] for x in fs)}
        d["length_by_stage"]=dict(Counter(k[-1].split("-")[0] for k,e in resp.items() if k[0]==model and e["finish"]=="length"))
        d["paired_interaction_pp"]=None
        # Logical bounds only, no missing-at-random assumption or imputation.
        observed_delta=(d[ARMS[1]]["marker"]-d[ARMS[1]]["last"])-(d[ARMS[0]]["marker"]-d[ARMS[0]]["last"])
        absent=2*n-sum(d[a]["n"] for a in ARMS)
        d["all_assigned_bounds_pp"]=[round(100*(observed_delta+s*absent)/n,4) for s in (-1,1)]
        d["paired_tasks"]=sum(all((model,c,a) in finals for a in ARMS) for c in ids)
        if all(d[a]["n"]==n for a in ARMS):
            v=[]
            for cid in sorted(ids):
                f,r=(finals[model,cid,a]["metrics"] for a in ARMS)
                v.append((r["answer_marker_correct"]-f["answer_marker_correct"])-
                         (r["last_number_correct"]-f["last_number_correct"]))
            rng=random.Random(17)
            boot=sorted(sum(rng.choices(v,k=n)) for _ in range(10000))
            d["paired_interaction_pp"]=[round(z*100/n,4) for z in (sum(v),boot[249],boot[9749])]
        info["models"][model]=d
    return info


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    print(json.dumps(analyze(p.parse_args().path),indent=2))
