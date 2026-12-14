"""Descriptive follow-up on the current-model panel; primary endpoint is separate."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from scripts.analyze_calibrated_transfer import analyze
from scripts.frontier_transfer import ARMS, MODELS, cases, math_score
from scripts.gem_upstream_check import upstream


def secondary(path, checkout):
    analyze(path)
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as f:
        events = list(map(json.loads, f))
    gold = {r["case_id"]: r["gold"] for r in cases()}
    score = upstream(checkout)
    result = {}
    for model in MODELS:
        e = [x for x in events if x.get("model") == model]
        rows = {
            (x["case"], x["arm"]): x["response"]
            for x in e
            if x["event"] == "response" and x["stage"] == "answer" and x["response"]
        }
        group = {}
        for arm in ARMS:
            pairs = [
                (score(t, gold[c]), math_score(t, gold[c])["last_number_correct"])
                for (c, a), t in rows.items()
                if a == arm
            ]
            group[arm] = {
                "n": len(pairs),
                "upstream_correct": sum(a for a, _ in pairs),
                "last_only": sum(b and not a for a, b in pairs),
                "upstream_only": sum(a and not b for a, b in pairs),
            }
        paired = {c for c, a in rows if a == ARMS[0] and (c, ARMS[1]) in rows}
        for metric in ["answer_marker_correct", "last_number_correct"]:
            directions = Counter(
                int(math_score(rows[c, ARMS[1]], gold[c])[metric])
                - int(math_score(rows[c, ARMS[0]], gold[c])[metric])
                for c in paired
            )
            group[metric] = {
                "rebuild_only": directions[1],
                "full_only": directions[-1],
                "same": directions[0],
            }
        result[model] = group
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("checkout", type=Path)
    a = p.parse_args()
    print(json.dumps(secondary(a.path, a.checkout), indent=2))
