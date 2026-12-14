"""Separate no-retry current-model calibration and held-out experiment."""
import argparse
import gzip
import json
import math
import random
from pathlib import Path

from pink_elephant.budget import BudgetLedger
from pink_elephant.external import MATH_SYSTEM, digest
from scripts.frontier_transfer import MODELS, ROOT, cases, run

CAL = Path("runs/frontier-calibration-v2")
STUDY = Path("runs/frontier-study-v2")
FROZEN = Path("studies/frontier-study-v2.json")
LEDGER = ROOT/"budget.sqlite"
ORIGINAL = Path("results/frontier-transfer-dec14/events.jsonl.gz")
ALLOWANCE = 200000
CAL_CASES = [
    ("tiles", ["A studio receives six cartons of tiles.", "Each carton contains eighteen tiles.",
               "Four tiles in each carton are broken.", "The studio already has thirty usable tiles.",
               "It sets aside twelve usable tiles.", "How many usable tiles remain available?"], "102"),
    ("ferry", ["A ferry operator sells commuter passes.", "One pass covers five crossings.",
               "On Monday the operator sells eight passes.", "On Tuesday it sells three more passes than on Monday.",
               "Four customers each refund one unused pass.", "How many crossings do the remaining passes cover?"], "75"),
]


def shared():
    if not LEDGER.exists():
        raise ValueError("original shared ledger required")
    charges = BudgetLedger(LEDGER,15).snapshot()["charges"]
    if set(charges) != {"settled"}:
        raise ValueError("unsettled prior balance")
    return charges["settled"]["debit_usd"]


def calibration(key):
    if not math.isclose(shared(),0.762504):
        raise ValueError("unexpected starting balance")
    rows = [{"case_id":i,"turns":t,"gold":g,"system":MATH_SYSTEM} for i,t,g in CAL_CASES]
    path = Path("runs/frontier-calibration-v2-manifest.json")
    with path.open("x") as f:
        json.dump({r["case_id"]:digest(r) for r in rows},f)
    run(key,rows=rows,root=CAL,manifest=path,budget=LEDGER,
        caps={m:[1536,1024,1536] for m in MODELS},allowance=50000,tolerate_empty=True)


def design():
    events = list(map(json.loads,(CAL/"events.jsonl").read_text().splitlines()))
    if events[-1]["event"] != "terminal" or events[-1]["halted"] or sum(e["event"]=="final" for e in events)!=8:
        raise ValueError("incomplete calibration")
    caps = {}
    for model in MODELS:
        rs = [e for e in events if e["event"]=="response" and e["model"]==model]
        if any(e["finish"]!="stop" or not e["response"] for e in rs):
            raise ValueError("calibration hit a limit")
        caps[model] = []
        for stage,floor in [("prefix",384),("spec",512),("answer",768)]:
            peak = max(e["usage"]["completion_tokens"] for e in rs if e["stage"].split("-")[0]==stage)
            caps[model].append(max(floor,128*math.ceil(1.75*peak/128)))
    with gzip.open(ORIGINAL,"rt") as stream:
        touched = {e["case"] for line in stream if (e:=json.loads(line))["event"]=="request"}
    rows = [r for r in cases() if r["case_id"] not in touched]
    assert len(rows)==45
    random.Random(20261214).shuffle(rows)
    spent = shared()
    for n in range(len(rows),0,-1):
        turns = sum(len(r["turns"])-1 for r in rows[:n])
        bound = sum((ALLOWANCE*pin+(turns*caps[m][0]+n*caps[m][1]+2*n*caps[m][2])*pout)/1e6
                    for m,(_,pin,pout) in MODELS.items())
        if bound+spent+0.25 <= 15:
            return rows[:n], {"caps":caps,"already_settled":round(spent,8),"max_nominal_usd":bound,
                              "tasks":n,"prefix_calls_per_model":turns,"untouched_pool":45}
    raise ValueError("panel cannot fit")


def freeze():
    rows,settings=design()
    with FROZEN.open("x") as f:
        json.dump({r["case_id"]:digest(r) for r in rows},f,indent=2)
    with FROZEN.with_suffix(".settings.json").open("x") as f:
        json.dump(settings,f,indent=2)
    print(settings)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=["calibrate","freeze","study"])
    parser.add_argument("--key-file",type=Path)
    args=parser.parse_args()
    if args.phase=="calibrate":
        calibration(args.key_file)
    elif args.phase=="freeze":
        freeze()
    else:
        rows,settings=design()
        assert json.loads(FROZEN.with_suffix(".settings.json").read_text())==settings
        run(args.key_file,rows=rows,root=STUDY,manifest=FROZEN,budget=LEDGER,
            caps=settings["caps"],allowance=ALLOWANCE,tolerate_empty=True)
