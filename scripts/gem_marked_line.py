"""Post-hoc marked-line diagnostic on the two focal policies. Offline only."""
import gzip
import json
import re
from pathlib import Path

from pink_elephant.external import math_score, number


def marked_line(text, gold):
    frozen = math_score(text, gold)
    if frozen["answer_marker_present"]:
        return frozen["answer_marker_correct"]
    lines = re.findall(r"(?im)^[^\S\r\n]*ANSWER:([^\r\n]*)$", text)
    tokens = re.findall(r"[-+]?\d[\d,]*(?:\.\d+)?", lines[-1]) if lines else []
    return len(tokens) == 1 and number(tokens[0]) == number(gold)


def focal_panels():
    plan = json.loads(Path("studies/acl2027-external-plan.json").read_text())
    gold = {c["case_id"]: c["gold"] for c in plan["cases"] if c["benchmark"] == "lic_math"}
    arms = ("full_context", "spec_rebuild")
    assert len(gold) == 48
    for tag in ("openai", "deepseek", "astra"):
        flagship = tag == "astra"
        path = ("results/flagship-math-20261212/events.jsonl.gz" if flagship else
                f"results/acl2027-external/generation-{tag}.events.jsonl.gz")
        rows = {}
        with gzip.open(path, "rt") as events:
            for line in events:
                e = json.loads(line)
                if e["event"] != ("response" if flagship else "external_response") or e["stage"] != "answer":
                    continue
                task, arm = (e["case"], e["arm"]) if flagship else (e["case_id"], e["condition"])
                if task not in gold or arm not in arms:
                    continue
                if (task, arm) in rows:
                    raise ValueError("duplicate answer")
                text = e["response"]
                rows[task, arm] = (text, gold[task])
        if set(rows) != {(t, a) for t in gold for a in arms}:
            raise ValueError("incomplete panel")
        yield tag, rows


def report():
    arms = ("full_context", "spec_rebuild")
    for tag, panel in focal_panels():
        rows = {}
        for key, (text, gold) in panel.items():
            m = math_score(text, gold)
            rows[key] = (m["answer_marker_correct"], marked_line(text, gold), m["last_number_correct"])
        print(tag, {a: list(map(sum, zip(*(v for (_, arm), v in rows.items() if arm == a)))) for a in arms})
        print("Last-only credits also recovered on a marked line:",
              {a: sum(not s and b and l for (t, arm), (s, b, l) in rows.items() if arm == a)
               for a in arms})


if __name__ == "__main__":
    report()
