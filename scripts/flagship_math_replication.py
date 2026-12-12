"""Fixed 48-task, three-policy GPT-6.2 Astra extension. No retries or substitutions."""
import argparse
import json
import math
import random
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pink_elephant.adapters.openrouter import read_key_file
from pink_elephant.budget import BudgetLedger
from pink_elephant.external import digest, generate_prefix, math_score, policy
from scripts.prepare_external import PLAN, load_cases

MODEL = "openai/gpt-6.2-astra"
ROOT = Path("runs/flagship-math-20261212")
ARMS = ("full_context", "spec_rebuild", "ac3_reset")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    args = parser.parse_args()
    cases = [c for c in load_cases(json.loads(PLAN.read_text())) if c["benchmark"] == "lic_math"]
    assert len(cases) == 48 and sum(len(c["turns"])-1 for c in cases) == 216
    random.Random(17).shuffle(cases)
    key = read_key_file(args.key_file)
    ROOT.mkdir(exist_ok=False)
    ledger = BudgetLedger(ROOT/"additional-budget.sqlite", 50)
    stop = threading.Event()
    lock = threading.Lock()
    input_remaining = 3_700_000  # $29.60 input + at most $17.70 output on the fixed panel.
    # Extra ledger is never reinitialized on failure. Account settings remain untouched.
    with (ROOT/"events.jsonl").open("x", buffering=1) as log:
        def emit(**row):
            with lock:
                log.write(json.dumps(row) + "\n")
        emit(event="start", model=MODEL, cases=[c["case_id"] for c in cases], arms=ARMS,
             primary="marker minus last-number change in rebuild-minus-full; paired by task",
             secondary="rebuild minus AC3 Reset", cap_usd=50, workers=4,
             reasoning="low", temperature="provider default", prefix_cap=512, prep_cap=768,
             final_cap=1536, max_total_calls=504, seed=17)

        def episode(case):
            cid = case["case_id"]
            def callback(arm):
                def call(stage, system, messages):
                    nonlocal input_remaining
                    if stop.is_set():
                        raise InterruptedError("panel halted")
                    seq = [{"role": "system", "content": system}, *messages]
                    output = 512 if arm == "prefix" else 1536 if stage == "answer" else 768
                    input_bound = 512 + sum(32 + len(m["content"].encode()) for m in seq)
                    # Byte-based ceiling plus framing for text only; never truncate histories.
                    if input_bound > 16000:
                        raise ValueError("input ceiling exceeded")
                    with lock:
                        if input_bound > input_remaining:
                            raise ValueError("panel input allowance exhausted")
                        input_remaining -= input_bound
                    reserve = 2 * (input_bound*8 + output*40)/1e6
                    payload = {"model": MODEL, "messages": seq, "max_tokens": output,
                               "reasoning": {"effort": "low"}, "stream": False,
                               "provider": {"only": ["openai"], "allow_fallbacks": False,
                                            "require_parameters": True,
                                            "max_price": {"prompt": 8, "completion": 40, "request": 0}}}
                    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
                        data=json.dumps(payload).encode(), headers={"Authorization": "Bearer "+key,
                        "Content-Type": "application/json"})
                    token = ledger.reserve(reserve, MODEL)
                    emit(event="request", case=cid, arm=arm, stage=stage, prompt_hash=digest(payload))
                    try:
                        with urllib.request.urlopen(req, timeout=180) as response:
                            data = json.load(response)
                        usage = data["usage"]
                        actual = usage["cost"]
                        if usage.get("is_byok"):
                            actual += usage["cost_details"]["upstream_inference_cost"]
                        if not math.isfinite(actual) or actual < 0:
                            raise ValueError("invalid usage")
                    except Exception:
                        stop.set()
                        ledger.settle(token, None)
                        raise
                    ledger.settle(token, actual)
                    choice = data["choices"][0]
                    answer = choice["message"]["content"]
                    if not isinstance(answer, str):
                        raise TypeError("missing response")
                    emit(event="response", case=cid, arm=arm, stage=stage, response=answer,
                         usage=usage, provider=data.get("provider"), model=data["model"],
                         response_id=data["id"], finish=choice.get("finish_reason"))
                    return answer
                return call
            try:
                messages = generate_prefix(case, callback("prefix"))
                arms = list(ARMS)
                random.Random(cid).shuffle(arms)
                for arm in arms:
                    answer, meta = policy(case, messages, arm, callback(arm))
                    emit(event="final", case=cid, arm=arm, metadata=meta, metrics=math_score(answer, case["gold"]))
            except Exception as exc:
                stop.set()
                emit(event="halt", case=cid, reason=type(exc).__name__, status=getattr(exc, "code", None))
                raise
        try:
            # First whole task sequential: a route failure does not fan out.
            episode(cases[0])
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(episode, cases[1:]))
        finally:
            emit(event="terminal", halted=stop.is_set(), ledger=ledger.snapshot())


if __name__ == "__main__":
    main()
