"""Offline four-task cross-model prefix replay; descriptive pilot, not confirmation."""
import argparse
import gzip
import json
import random
from pathlib import Path

from pink_elephant.external import digest, generate_prefix, math_score, policy
from scripts.prepare_external import PLAN, load_cases


def main():
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkpoint", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    cases = sorted((c for c in load_cases(json.loads(PLAN.read_text())) if c["benchmark"] == "lic_math"),
                   key=lambda c: c["case_id"])
    chosen = random.Random(20261212).sample(cases, 4)
    source = Path("results/acl2027-external/generation-openai.events.jsonl.gz")
    with gzip.open(source, "rt") as f:
        prefixes = {(e["case_id"], e["stage"]): e["response"] for e in map(json.loads, f)
                    if e["event"] == "external_response" and e["condition"] == "prefix"}
    model, tokenizer = load(str(args.checkpoint.resolve(strict=True)))
    with args.output.open("x") as out:
        def log(event):
            out.write(json.dumps(event) + "\n")
            out.flush()
        log({"event": "start", "snapshot": args.checkpoint.name, "tasks": [c["case_id"] for c in chosen],
             "prefix_source": str(source), "greedy": True, "max_tokens": 512, "thinking_requested": False})
        for case in chosen:
            cid = case["case_id"]
            messages = generate_prefix(case, lambda stage, *_, cid=cid: prefixes[cid, stage])
            for arm in ("full_context", "assistant_omission"):
                def call(stage, system, turns, *, cid=cid, arm=arm, case=case):
                    prompt = tokenizer.apply_chat_template([{"role": "system", "content": system}, *turns],
                        tokenize=False, add_generation_prompt=True, enable_thinking=False)
                    answer = generate(model, tokenizer, prompt=prompt, max_tokens=512,
                                      sampler=make_sampler(temp=0), verbose=False)
                    log({"event": "answer", "case_id": cid, "arm": arm, "prompt_hash": digest(prompt),
                         "response": answer, "metrics": math_score(answer, case["gold"])})
                    return answer
                policy(case, messages, arm, call)
        log({"event": "complete"})


if __name__ == "__main__":
    main()
